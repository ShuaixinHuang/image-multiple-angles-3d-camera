import shutil
import subprocess
import unittest

from camera_geometry import camera_math_js
from core import CAMERA_3D_JS


@unittest.skipUnless(shutil.which("node"), "Node.js required for camera callbacks")
class SnapTests(unittest.TestCase):
    def test_keyboard_wrap_clamp_reset_and_browser_shortcuts(self):
        start = CAMERA_3D_JS.index("canvas.addEventListener('keydown'")
        keys = CAMERA_3D_JS[start:CAMERA_3D_JS.index("});", start) + 3]
        subprocess.run(["node", "-"], text=True, encoding="utf-8", check=True, input="""
const assert = require('node:assert/strict');
let press, azimuthAngle = 0, elevationAngle = 0, distanceFactor = 1;
let isDragging = false, writes = 0, cancelled = 0;
const canvas = {addEventListener(_, fn) { press = fn; }};
function cancelSnap() { cancelled++; }
function updatePositions() {}
function updatePropsAndTrigger() { writes++; }
""" + camera_math_js() + keys + """
function key(key, options={}) { press({key, preventDefault(){}, ...options}); }
key('ArrowLeft');
assert.equal(azimuthAngle, 315);
key('ArrowRight');
assert.equal(azimuthAngle, 0);
for (let i=0;i<30;i++) { key('ArrowUp'); key('+'); }
assert.equal(elevationAngle, 60);
assert.equal(distanceFactor, 0.6);
for (let i=0;i<30;i++) { key('ArrowDown'); key('-'); }
assert.equal(elevationAngle, -30);
assert.equal(distanceFactor, 1.8);
key('Home');
assert.deepEqual([azimuthAngle, elevationAngle, distanceFactor], [0,0,1]);
const count = writes;
key('Tab'); key('+',{ctrlKey:true}); key('ArrowRight',{altKey:true});
isDragging = true;
key('ArrowLeft');
assert.equal(writes, count);
assert.equal(cancelled, count);
""")

    def test_missing_three_stops_polling_with_localized_fallback(self):
        subprocess.run(["node", "-"], text=True, encoding="utf-8", check=True, input="""
const assert = require('node:assert/strict');
let now = 0;
const Date = {now: () => now};
const props = {fallbackText: 'Use sliders'};
const wrapper = {isConnected:true, style:{}, setAttribute(name,value){this[name]=value;}};
const element = {querySelector: () => wrapper};
function setTimeout(fn, ms) { now += ms; assert.ok(now <= 8000); fn(); }
""" + CAMERA_3D_JS + """
assert.equal(wrapper.role, 'status');
assert.equal(wrapper.textContent, props.fallbackText);
""")

    def test_new_input_supersedes_an_unfinished_snap(self):
        events = CAMERA_3D_JS.split("const canvas = renderer.domElement;", 1)[1].split(
            "function render()", 1
        )[0]
        bindings = CAMERA_3D_JS[CAMERA_3D_JS.index("wrapper._updateFromProps ="):]
        bindings = bindings.split("let lastImageUrl", 1)[0]
        subprocess.run(["node", "-"], text=True, check=True, input="""
const assert = require('node:assert/strict');
const wrapper = {}, canvas = {style:{}, addEventListener(){}, setAttribute(){}};
const props = {keyboardHelp: 'Camera'};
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
