import shutil
import subprocess
import unittest

from core import CAMERA_3D_JS


@unittest.skipUnless(shutil.which("node"), "Node.js required for camera callbacks")
class SnapTests(unittest.TestCase):
    def test_new_input_supersedes_an_unfinished_snap(self):
        events = CAMERA_3D_JS.split("const canvas = renderer.domElement;", 1)[1].split(
            "function render()", 1
        )[0]
        bindings = CAMERA_3D_JS[CAMERA_3D_JS.index("wrapper._updateFromProps ="):]
        bindings = bindings.split("let lastImageUrl", 1)[0]
        subprocess.run(["node", "-"], text=True, check=True, input="""
const assert = require('node:assert/strict');
const wrapper = {}, canvas = {style:{}, addEventListener(){}};
let azimuthAngle = 0, elevationAngle = 0, distanceFactor = 1;
let isDragging = false, dragTarget, now = 0, writes = 0;
const Date = {now: () => now};
const frames = new Map();
function requestAnimationFrame(fn) { frames.set(1, fn); return 1; }
function cancelAnimationFrame(id) { frames.delete(id); }
function updatePositions() {}
function updateTextureFromUrl() {}
function updatePropsAndTrigger() { writes++; }
const snapAzimuth = () => 45, snapToNearest = () => 0, elevationSteps = [];
""" + events + bindings + """
function release() {
    dragTarget = {material:{},scale:{setScalar(){}}};
    azimuthAngle = 40;
    onMouseUp();
}
function finish() {
    now += 250;
    const pending = [...frames.values()];
    frames.clear();
    pending.forEach(fn => fn());
}
release();
finish();
assert.equal(azimuthAngle, 45);
assert.equal(writes, 1);
release();
wrapper._updateFromProps({azimuth:180});
finish();
assert.equal(azimuthAngle, 180);
assert.equal(writes, 1);
release();
wrapper._resetCamera();
finish();
assert.equal(azimuthAngle, 0);
assert.equal(writes, 2);
""")
