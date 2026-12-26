"""Shared Gradio controls. All mutable data belongs to the current gr.State."""

import gradio as gr

import core
from generation_recipes import export_recipes, restore_recipe
from session_results import PendingBatch, Result, export_history, gallery_items, image_signature


def _source_signature(image):
    return image_signature(image, use_original=core.infer_camera_edit is not core._infer_dashscope)


class BatchPanel:
    def __init__(self, text):
        self.text = text
        self.pending = gr.State(None)
        with gr.Accordion(text["batch_title"], open=False):
            gr.Markdown(text["batch_desc"])
            self.check = gr.CheckboxGroup(
                choices=text["batch_choices"], value=[], label=text["preset_title"],
                interactive=True,
            )
            with gr.Row():
                all_views = gr.Button(text["select_all"], size="sm")
                clear = gr.Button(text["select_none"], size="sm")
            estimate = gr.Markdown(self.preview([]))
            self.start = gr.Button(text["batch_btn"])
            self.status = gr.Markdown()
            self.resume = gr.Button(visible=False, variant="primary")
            self.gallery = gr.Gallery(
                label=text["batch_gallery"], columns=3, height=280, interactive=False,
                object_fit="contain",
            )
        all_views.click(lambda: list(core.PRESET_MAP), outputs=self.check, queue=False)
        clear.click(lambda: [], outputs=self.check, queue=False)
        self.check.change(self.preview, self.check, estimate, queue=False, show_progress="hidden")

    def preview(self, keys):
        names = [self.text["preset_names"][k] for k in keys or []]
        return self.text["estimate"].format(len(names), " → ".join(names))

    def finish(self, image, keys, settings, history, results, seed, recipes, previous):
        labels = self.text["preset_names"]
        new = [
            Result(output, f"{labels[key]} · seed={recipe['seed']}", recipe)
            for (output, key), recipe in zip(results, recipes)
        ]
        completed = (previous.completed if previous else []) + new
        remaining = tuple(keys[len(new):])
        pending = None
        status = self.text["batch_done"].format(len(completed))
        if remaining:
            pending = PendingBatch(_source_signature(image), remaining, settings, completed)
            status = self.text["batch_pending"].format(
                len(completed), " → ".join(labels[k] for k in remaining)
            )
        return (
            gallery_items(completed), new[::-1] + list(history or []), seed,
            pending, status, gr.update(visible=bool(remaining),
                                       value=self.text["resume"].format(len(remaining))),
            export_recipes([item.recipe for item in completed]),
        )

    def bind(self, run, image, settings, history, seed, recipe_json):
        def resume_batch(img, pending, hist_list):
            if not pending or img is None or _source_signature(img) != pending.source:
                raise gr.Error(self.text["wrong_source"])
            return run(img, pending.remaining, *pending.settings, hist_list, previous=pending)

        outputs = [self.gallery, history, seed, self.pending, self.status, self.resume, recipe_json]
        self.start.click(
            run, [image, self.check, *settings, history], outputs,
            concurrency_id="generation", show_progress_on=self.gallery,
        )
        self.resume.click(
            resume_batch, [image, self.pending, history], outputs,
            concurrency_id="generation", show_progress_on=self.gallery,
        )


class HistoryPanel:
    def __init__(self, text):
        self.text = text
        # Keep lossless local history separate from the batch preview's WebP cache.
        self.gallery = gr.Gallery(
            label=text["history_label"], columns=3, height=420, show_label=False,
            interactive=False, object_fit="contain", format="png",
        )
        self.choice = gr.Dropdown(choices=[], value=None, label=text["pick_result"], interactive=True)
        with gr.Row():
            self.reuse = gr.Button(text["reuse"], variant="primary")
            self.remove = gr.Button(text["remove"])
            self.clear = gr.Button(text["clear_history_btn"], variant="stop")
        gr.Markdown(text["export_help"])
        self.export = gr.Button(text["export"])
        self.archive = gr.File(label=text["archive"], visible=False, interactive=False)

    def bind(self, history, batch, controls, recipe_json, recipe_entry, tabs):
        def refresh_history(records):
            options = [(f"{i} · {r.caption}", r.id) for i, r in enumerate(records, 1)]
            return (gallery_items(records), gr.update(choices=options, value=None),
                    gr.update(visible=False, value=None))

        def select_result(records, evt: gr.SelectData):
            if evt.selected and isinstance(evt.index, int) and 0 <= evt.index < len(records):
                return records[evt.index].id
            return None

        def selected(records, uid):
            for item in records:
                if item.id == uid:
                    return item
            raise gr.Error(self.text["no_selection"])

        def reuse_result(records, uid):
            text = export_recipes([selected(records, uid).recipe])
            try:
                return (*restore_recipe(text), text, 1, gr.Tabs(selected="main"))
            except ValueError as error:
                raise gr.Error(self.text["err_recipe"].format(error)) from error

        def remove_result(records, uid):
            item = selected(records, uid)
            return [r for r in records if r.id != item.id]

        def export_results(records):
            if not records:
                raise gr.Error(self.text["history_empty"])
            try:
                path = export_history(records, self.archive.move_resource_to_block_cache)
            except Exception as error:
                raise gr.Error(self.text["export_error"]) from error
            return gr.update(visible=True, value=path)

        history.change(
            refresh_history, history, [self.gallery, self.choice, self.archive],
            show_progress="hidden",
        )
        self.gallery.select(select_result, history, self.choice, queue=False)
        self.reuse.click(
            reuse_result, [history, self.choice], [*controls, recipe_json, recipe_entry, tabs],
        )
        self.remove.click(remove_result, [history, self.choice], history, concurrency_id="generation")
        self.clear.click(
            lambda: ([], None, "", gr.update(visible=False), []),
            outputs=[history, batch.pending, batch.status, batch.resume, batch.gallery],
            concurrency_id="generation",
        )
        self.export.click(export_results, history, self.archive, concurrency_id="generation")


def bind_camera_presets(text, camera, sliders):
    """Remember only camera poses, independently of generated images or seeds."""
    with gr.Accordion(text["my_poses"], open=False):
        poses = gr.State([])
        choice = gr.Dropdown(choices=[], value=None, label=text["pose_label"], interactive=True)
        with gr.Row():
            save = gr.Button(text["save_pose"], size="sm")
            apply = gr.Button(text["apply_pose"], size="sm")
            remove = gr.Button(text["remove_pose"], size="sm")

    def options(items, index):
        labels = [(f"{az}° / {el}° / ×{dist:.2f}", i)
                  for i, (az, el, dist) in enumerate(items)]
        return items, gr.update(choices=labels, value=index)

    def save_pose(items, az, el, dist):
        pose = (az, el, dist)
        if pose in items:
            return options(items, items.index(pose))
        return options([*items, pose], len(items))

    def lookup(items, index):
        if type(index) is not int or not 0 <= index < len(items):
            raise gr.Error(text["no_pose"])
        return items[index]

    def apply_pose(items, index):
        az, el, dist = lookup(items, index)
        return {"azimuth": az, "elevation": el, "distance": dist}, az, el, dist

    def remove_pose(items, index):
        lookup(items, index)
        return options(items[:index] + items[index + 1:], None)

    save.click(save_pose, [poses, *sliders], [poses, choice])
    apply.click(apply_pose, [poses, choice], [camera, *sliders])
    remove.click(remove_pose, [poses, choice], [poses, choice])
