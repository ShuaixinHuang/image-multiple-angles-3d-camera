"""
app_en.py — English edition entry point

Run this file to launch a fully English web UI.
All shared logic (3D widget, API call, helpers) is imported from core.py.
"""

from pathlib import Path

import gradio as gr

import core
from camera_geometry import snap_camera_angles
from generation_recipes import export_recipes, make_recipe, restore_recipe

from core import (
    CameraControl3D,
    MAX_SEED,
    PRESETS,
    PRESET_MAP,
    THREE_JS_HEAD,
    combined_css,
    update_dimensions_on_upload,
    image_to_data_url,
)
from session_results import Result
from workflow_ui import BatchPanel, HistoryPanel, bind_camera_presets

# ====================== English strings ======================
T = {
    "recipe_title": "💾 Save / Reuse Generation Settings",
    "recipe_help": "Successful generations record their settings here. Copy or download the JSON, then paste it back, choose an entry and apply. Batch entries follow gallery order. Use the same input image. Applying settings does not call the API and turns off seed randomization.",
    "recipe_label": "Generation Settings JSON",
    "recipe_entry": "Entry to apply (starting at 1)",
    "recipe_apply": "↩️ Apply Settings to Controls",
    "err_recipe": "Cannot apply settings: {}",
    "err_seed": "Seed must be an integer between 0 and 2147483647",
    "title": "🎬 3D Camera Control · Multi-Angle Image Generation",
    "subtitle": "Upload an image → drag the 3D camera or use sliders → generate any viewpoint",
    "badge_api": "API Powered",
    "badge_3d": "3D Interactive",
    "badge_multi": "8×4 Views",
    "badge_realtime": "Live Preview",
    "input_panel": "📷 Input & Control",
    "input_label": "Input Image",
    "ctrl_title": "🎮 3D Camera Control",
    "ctrl_hint": "Drag the green handle for azimuth and the pink handle for elevation. Use the slider below for distance.",
    "reset_btn": "🔄 Reset View",
    "preset_title": "⚡ Quick Presets",
    "run_btn": "🚀 Generate",
    "slider_title": "🎚️ Slider Controls",
    "az_label": "Azimuth (Horizontal Rotation)",
    "az_info": "0°=front  90°=right  180°=back  270°=left",
    "el_label": "Elevation (Vertical Angle)",
    "el_info": "-30°=low angle  0°=eye level  60°=high angle",
    "dist_label": "Distance",
    "dist_info": "0.6=close-up  1.0=medium  1.8=wide",
    "prompt_label": "Generated Prompt",
    "prompt_init": "<sks> front view eye-level shot medium shot",
    "output_panel": "🖼️ Output",
    "output_label": "Output Image",
    "output_placeholder": None,
    "history_label": "History",
    "adv_title": "⚙️ Advanced Settings",
    "seed_label": "Seed",
    "randomize_label": "Randomize Seed",
    "size_label": "Output Size",
    "err_size": "Enter positive dimensions as width*height, e.g. 1024*768.",
    "size_info": "Format: width*height, e.g. 1024*1024",
    "neg_label": "Negative Prompt",
    "neg_info": "Elements you do not want in the result",
    "neg_default": " ",
    "preset_names": {
        "front": "Front",
        "right": "Right",
        "back": "Back",
        "left": "Left",
        "aerial": "Aerial",
        "closeup": "Close-up",
    },
    "err_no_image": "Please upload an image first",
    "err_api": "API error: {} - {}",
    "err_no_output": "The service returned no image.",
    "err_call": "Call failed: {}",
    "err_no_preset": "Please select at least one viewpoint",
    "download_label": "Download Result",
    "info_label": "Generation Info",
    "info_template": "**Prompt**: `{prompt}`\n\n**Seed**: {seed}\n\n**Size**: {size}\n\n**View**: {view}",
    "info_empty": "No generation yet. Click **Generate** and the info will appear here.",
    "batch_title": "🔀 Batch Viewpoint Generation",
    "batch_desc": "Select the viewpoints you want, and generate them all in one batch (sequential calls, billed per view)",
    "batch_choices": [
        ("Front view", "front"),
        ("Right view", "right"),
        ("Back view", "back"),
        ("Left view", "left"),
        ("Aerial view", "aerial"),
        ("Close-up", "closeup"),
    ],
    "batch_btn": "Start new batch",
    "batch_gallery": "Batch Results",
    "batch_partial": "{} failed. Batch stopped. Kept the first {} result(s). {}",
    "select_all": "Select all",
    "select_none": "Clear selection",
    "estimate": "Planned model calls · {}　{}",
    "batch_done": "All {} views completed.",
    "batch_pending": "{} views completed. Remaining in order: {}. Resuming uses the original image and settings. A timed-out request may already have been billed.",
    "resume": "Resume remaining views ({})",
    "wrong_source": "Use the original image to resume, or start a new batch.",
    "pick_result": "Select an entry or click a thumbnail above",
    "reuse": "Reuse settings on main tab",
    "remove": "Remove selected entry",
    "no_selection": "Select a history entry first.",
    "export_help": "The ZIP pairs each image with its settings and prompts, newest first. Export before temporary image links expire.",
    "export": "Prepare history ZIP",
    "archive": "Download images and settings",
    "export_error": "Some images could not be read. Temporary links may have expired. Download available images individually.",
    "my_poses": "My camera poses · this session",
    "pose_label": "Azimuth / elevation / distance",
    "save_pose": "Save current pose",
    "apply_pose": "Apply pose",
    "remove_pose": "Remove pose",
    "no_pose": "Choose a saved pose first.",
    "keys_help": "Focus the preview to use arrow keys for angles, + / − for distance and Home to reset.",
    "preview_fallback": "3D preview unavailable. Use the sliders below to adjust the camera.",
    "readout": ["Az", "El", "D"],
    "view_desc": {
        "front": "Front / Eye-level / Medium",
        "right": "Right / Eye-level / Medium",
        "back": "Back / Eye-level / Medium",
        "left": "Left / Eye-level / Medium",
        "aerial": "Front / High-angle / Medium",
        "closeup": "Front / Eye-level / Close-up",
        "custom": "Custom view",
    },
    "foot": "Default backend: Qwen-Image-Edit-Plus · Replaceable with other image models · 3D control built with Three.js · Build your own open-source project",
    "example_title": "Example Image",
    "tab_main": "🎬 Main",
    "tab_history": "📚 History",
    "history_page_title": "History",
    "history_page_desc": "History lasts for this session. Reuse restores settings without calling the model. Supply the original image yourself.",
    "history_empty": "No history yet. Generate some on the Main tab!",
    "view_history_btn": "📚 View History",
    "clear_history_btn": "🗑️ Clear History",
    "history_cleared": "History cleared",
}


def make_preset_handler(az, el, dist):
    def handler():
        return (
            {"azimuth": az, "elevation": el, "distance": dist},
            az, el, dist,
        )
    return handler


def build_ui():
    return build_localized_ui(T)


def build_localized_ui(T):
    with gr.Blocks(title=T["title"]) as demo:

        # —— Hero ——
        gr.Markdown(f"# {T['title']}\n\n{T['subtitle']}")
        gr.Markdown(
            f'<div class="hero-badges">'
            f'<span class="badge badge-blue">{T["badge_api"]}</span>'
            f'<span class="badge badge-green">{T["badge_3d"]}</span>'
            f'<span class="badge badge-purple">{T["badge_multi"]}</span>'
            f'<span class="badge badge-blue">{T["badge_realtime"]}</span>'
            f'</div>'
        )

        # Session-level history state (avoids multi-user conflicts)
        history_state = gr.State([])

        with gr.Tabs() as tabs:
            # ==================== Tab 1: Main ====================
            with gr.Tab(T["tab_main"], id="main"):
                with gr.Row(equal_height=False):
                    # —— Left: input & control ——
                    with gr.Column(scale=1, elem_id="col-container"):
                        gr.Markdown(f"## {T['input_panel']}")
                        image = gr.Image(label=T["input_label"], type="pil", height=300)

                        with gr.Accordion(T["example_title"], open=False):
                            gr.Examples(
                                examples=[[str(Path(__file__).resolve().with_name("1.png"))]],
                                inputs=image,
                                cache_examples=False,
                            )

                        gr.Markdown(f"### {T['preset_title']}")
                        preset_buttons = []
                        preset_handlers = []
                        with gr.Row():
                            for key, az, el, dist in PRESETS:
                                btn = gr.Button(T["preset_names"][key], size="sm", elem_classes="preset-btn")
                                preset_buttons.append(btn)
                                preset_handlers.append(make_preset_handler(az, el, dist))

                        gr.Markdown(f"### {T['ctrl_title']}\n*{T['ctrl_hint']}*")
                        camera_3d = CameraControl3D(
                            fallbackText=T["preview_fallback"], keyboardHelp=T["keys_help"],
                            readoutLabels=T["readout"],
                            value={"azimuth": 0, "elevation": 0, "distance": 1.0},
                            elem_id="camera-3d-control",
                        )
                        gr.Markdown(T["keys_help"])
                        reset_btn = gr.Button(T["reset_btn"], size="sm")

                        run_btn = gr.Button(T["run_btn"], variant="primary", size="lg")

                        with gr.Accordion(T["slider_title"], open=True):
                            azimuth_slider = gr.Slider(
                                label=T["az_label"], minimum=0, maximum=315, step=45, value=0, info=T["az_info"]
                            )
                            elevation_slider = gr.Slider(
                                label=T["el_label"], minimum=-30, maximum=60, step=30, value=0, info=T["el_info"]
                            )
                            distance_slider = gr.Slider(
                                label=T["dist_label"], minimum=0.6, maximum=1.8, step=0.05, value=1.0, info=T["dist_info"]
                            )
                        sliders = [azimuth_slider, elevation_slider, distance_slider]
                        bind_camera_presets(T, camera_3d, sliders)

                    # —— Right: output ——
                    with gr.Column(scale=1, elem_id="col-container"):
                        gr.Markdown(f"## {T['output_panel']}")

                        result = gr.Image(label=T["output_label"], height=420, interactive=False)

                        info_box = gr.Markdown(
                            T["info_empty"], elem_classes="info-card"
                        )

                        view_history_btn = gr.Button(T["view_history_btn"], variant="secondary", size="sm")

                        batch = BatchPanel(T)

                        with gr.Accordion(T["adv_title"], open=False):
                            seed = gr.Slider(label=T["seed_label"], minimum=0, maximum=MAX_SEED, step=1, value=0)
                            randomize_seed = gr.Checkbox(label=T["randomize_label"], value=True)
                            size = gr.Textbox(label=T["size_label"], value="1024*1024", info=T["size_info"])
                            negative_prompt = gr.Textbox(
                                label=T["neg_label"], value=T["neg_default"], info=T["neg_info"]
                            )

                        with gr.Accordion(T["recipe_title"], open=False):
                            gr.Markdown(T["recipe_help"])
                            recipe_json = gr.Code(
                                value="", language="json", lines=8,
                                label=T["recipe_label"], interactive=True,
                                buttons=["copy", "download"],
                            )
                            recipe_entry = gr.Number(
                                label=T["recipe_entry"], value=1,
                                minimum=1, maximum=6, precision=0,
                            )
                            apply_recipe_btn = gr.Button(T["recipe_apply"])

            # ==================== Tab 2: History ====================
            with gr.Tab(T["tab_history"], id="history"):
                gr.Markdown(f"# {T['history_page_title']}\n\n{T['history_page_desc']}")
                history = HistoryPanel(T)

        gr.Markdown(f'<div class="foot-note">{T["foot"]}</div>')

        # ====================== Event bindings ======================
        def sync_3d_to_sliders(camera_value):
            if camera_value and isinstance(camera_value, dict):
                az = camera_value.get('azimuth', 0)
                el = camera_value.get('elevation', 0)
                dist = camera_value.get('distance', 1.0)
                return az, el, dist
            return gr.update(), gr.update(), gr.update()

        def sync_sliders_to_3d(az, el, dist):
            return {"azimuth": az, "elevation": el, "distance": dist}

        def sync_input_image(img):
            size_update = gr.skip() if img is None else update_dimensions_on_upload(img)
            return size_update, gr.update(imageUrl=image_to_data_url(img))

        def on_reset():
            return (
                {"azimuth": 0, "elevation": 0, "distance": 1.0},
                0, 0, 1.0,
            )

        def on_run(img, az, el, dist, sd, rs, sz, neg, hist_list):
            az, el = snap_camera_angles(az, el)
            try:
                url, new_seed, prompt = core.infer_camera_edit(
                    img, az, el, dist, sd, rs, sz, neg
                )
            except gr.Error as e:
                msg = str(e.message)
                if msg == "INVALID_SIZE":
                    raise gr.Error(T["err_size"])
                if msg.startswith("INVALID_SEED"):
                    raise gr.Error(T["err_seed"])
                if msg.startswith("IMAGE_REQUIRED"):
                    raise gr.Error(T["err_no_image"])
                if msg == "NO_OUTPUT_IMAGE":
                    raise gr.Error(T["err_no_output"])
                if msg.startswith("API_ERROR:"):
                    _, code, message = msg.split(":", 2)
                    raise gr.Error(T["err_api"].format(code, message))
                if msg.startswith("CALL_FAILED:"):
                    raise gr.Error(T["err_call"].format(msg.split(":", 1)[1]))
                raise
            # Accumulate history
            hist_list = list(hist_list) if hist_list else []
            # Info card
            view = T["view_desc"].get("custom", "Custom view")
            for k, v in PRESET_MAP.items():
                if v == (az, el, dist):
                    view = T["view_desc"].get(k, view)
                    break
            info = T["info_template"].format(prompt=prompt, seed=new_seed, size=sz, view=view)
            recipe = make_recipe(az, el, dist, new_seed, sz, neg, prompt)
            hist_list.insert(0, Result(url, f"{view} · seed={new_seed}", recipe))
            return url, new_seed, hist_list, info, export_recipes([recipe])

        def on_batch_run(img, keys, sd, rs, sz, neg, hist_list, *, previous=None):
            keys = tuple(dict.fromkeys(keys or ()))

            def report_partial(key, count, error):
                reason = str(error.message).split(":", 1)[-1]
                gr.Warning(T["batch_partial"].format(T["preset_names"][key], count, reason))

            try:
                results, final_seed, recipes = core.batch_infer_camera_edit(
                    img, keys, sd, rs, sz, neg, include_recipes=True, on_partial_error=report_partial
                )
            except gr.Error as e:
                msg = str(e.message)
                if msg == "INVALID_SIZE":
                    raise gr.Error(T["err_size"])
                if msg.startswith("INVALID_SEED"):
                    raise gr.Error(T["err_seed"])
                if msg.startswith("IMAGE_REQUIRED"):
                    raise gr.Error(T["err_no_image"])
                if msg.startswith("NO_PRESET"):
                    raise gr.Error(T["err_no_preset"])
                if msg == "NO_OUTPUT_IMAGE":
                    raise gr.Error(T["err_no_output"])
                if msg.startswith("API_ERROR:"):
                    _, code, message = msg.split(":", 2)
                    raise gr.Error(T["err_api"].format(code, message))
                if msg.startswith("CALL_FAILED:"):
                    raise gr.Error(T["err_call"].format(msg.split(":", 1)[1]))
                raise
            return batch.finish(img, keys, (sd, rs, sz, neg), hist_list,
                                results, final_seed, recipes, previous)

        def on_apply_recipe(text, entry):
            try:
                return restore_recipe(text, entry)
            except ValueError as exc:
                raise gr.Error(T["err_recipe"].format(exc)) from exc

        apply_recipe_btn.click(
            fn=on_apply_recipe,
            inputs=[recipe_json, recipe_entry],
            outputs=[camera_3d, azimuth_slider, elevation_slider, distance_slider,
                     seed, randomize_seed, size, negative_prompt],
        )

        # 3D → sliders
        camera_3d.change(
            fn=sync_3d_to_sliders,
            inputs=[camera_3d],
            outputs=[azimuth_slider, elevation_slider, distance_slider],
        )

        # Keyboard edits need not fire a pointer release.
        gr.on(
            triggers=[slider.input for slider in sliders],
            fn=sync_sliders_to_3d,
            inputs=sliders,
            outputs=[camera_3d],
            trigger_mode="always_last",
            show_progress="hidden",
        )

        # Preset buttons → 3D + sliders
        for btn, handler in zip(preset_buttons, preset_handlers):
            btn.click(
                fn=handler,
                inputs=[],
                outputs=[camera_3d, azimuth_slider, elevation_slider, distance_slider],
            )

        # Reset
        reset_btn.click(
            fn=on_reset,
            inputs=[],
            outputs=[camera_3d, azimuth_slider, elevation_slider, distance_slider],
        )

        # Generate
        run_btn.click(
            fn=on_run,
            inputs=[image, azimuth_slider, elevation_slider, distance_slider, seed, randomize_seed, size, negative_prompt, history_state],
            outputs=[result, seed, history_state, info_box, recipe_json],
            concurrency_id="generation",
        )

        settings = [seed, randomize_seed, size, negative_prompt]
        batch.bind(on_batch_run, image, settings, history_state, seed, recipe_json)
        history.bind(history_state, batch, [camera_3d, *sliders, *settings], recipe_json, recipe_entry, tabs)

        view_history_btn.click(
            fn=lambda: gr.Tabs(selected="history"),
            outputs=[tabs],
        )

        image.change(
            fn=sync_input_image,
            inputs=[image],
            outputs=[size, camera_3d],
        )

    return demo


if __name__ == "__main__":
    app = build_ui()
    app.launch(head=THREE_JS_HEAD, theme=gr.themes.Soft(), css=combined_css(), show_error=False)
