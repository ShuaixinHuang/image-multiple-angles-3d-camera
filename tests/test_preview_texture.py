import shutil
import subprocess
import unittest

from core import CAMERA_3D_JS


@unittest.skipUnless(shutil.which("node"), "Node.js required for preview callbacks")
class PreviewTextureTests(unittest.TestCase):
    def test_late_loads_cannot_replace_a_newer_image_or_undo_clear(self):
        # Run the actual plane setup and callbacks with a controllable texture loader.
        start = CAMERA_3D_JS.index("const planeMaterial")
        setup = CAMERA_3D_JS[start:CAMERA_3D_JS.index("if (props.imageUrl)", start)]
        subprocess.run(["node", "-"], check=True, input=r"""
const assert = require("node:assert/strict");
const callbacks = {};
class Resource {
    disposed = 0;
    dispose() { this.disposed++; }
}
const createPlaceholderTexture = () => new Resource();
const scene = { add() {}, remove() {} }, CENTER = {};
const THREE = {
    MeshBasicMaterial: class { constructor(opts) { Object.assign(this, opts); } },
    Mesh: class { constructor(g) { this.geometry = g; this.position = {copy() {}}; } },
    PlaneGeometry: class extends Resource {},
    TextureLoader: class { load(url, ok) { callbacks[url] = ok; } },
};
""" + setup + """
const original = targetPlane.geometry;
const placeholder = planeMaterial.map;
const image = () => Object.assign(new Resource(), {image: {width: 400, height: 300}});
const a = image(), b = image(), c = image();
updateTextureFromUrl("a");
updateTextureFromUrl("b");
callbacks.b(b);
callbacks.a(a);
assert.equal(planeMaterial.map, b);
assert.equal(a.disposed, 1);
assert.equal(b.disposed, 0);
assert.equal(original.disposed, 1);
assert.equal(placeholder.disposed, 1);
updateTextureFromUrl("c");
updateTextureFromUrl(null);
const cleared = planeMaterial.map;
callbacks.c(c);
assert.equal(planeMaterial.map, cleared);
assert.equal(cleared.disposed, 0);
assert.equal(b.disposed, 1);
assert.equal(c.disposed, 1);
""", text=True)
