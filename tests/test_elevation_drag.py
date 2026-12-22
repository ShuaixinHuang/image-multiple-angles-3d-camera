"""Optional projection check with the widget's Three.js version.

Run npm install --no-save --no-package-lock --ignore-scripts three@0.128.0
from the repository root before unittest discovery. No WebGL context is needed.
"""

import shutil
import subprocess
import unittest

from core import CAMERA_3D_JS


class ElevationDragTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js required")
    def test_drag_at_projected_handle_preserves_angle(self):
        if subprocess.run(["node", "-e", "try {require.resolve('three')} catch {process.exit(1)}"]).returncode:
            self.skipTest("Install three@0.128.0 to check ray intersections")

        start = CAMERA_3D_JS.index("function moveByMouse")
        move = CAMERA_3D_JS[start:CAMERA_3D_JS.index("canvas.addEventListener('mousedown'", start)]
        place = next(line for line in CAMERA_3D_JS.splitlines()
                     if "elevationHandle.position.set(" in line)
        subprocess.run(["node", "-"], check=True, text=True, timeout=10, input="""
const THREE = require('three');
const assert = require('node:assert/strict');
const CENTER = new THREE.Vector3(0, 0.75, 0), ELEVATION_RADIUS = 1.8;
const camera = new THREE.PerspectiveCamera(50, 1.6, 0.1, 1000);
camera.position.set(4.5, 3, 4.5);
camera.lookAt(CENTER);
camera.updateMatrixWorld();
const raycaster = new THREE.Raycaster(), mouse = new THREE.Vector2();
const intersection = new THREE.Vector3();
const elevationHandle = new THREE.Object3D(), dragTarget = elevationHandle;
dragTarget.userData.type = 'elevation';
const canvas = {getBoundingClientRect: () => ({left: 0, top: 0, width: 800, height: 500})};
const isDragging = true;
let elevationAngle;
function updatePositions() {}
""" + move + """
for (const angle of [-30, 0, 30, 60]) {
    const elRad = THREE.MathUtils.degToRad(angle);
""" + place + """
    const p = elevationHandle.position.clone().project(camera);
    const pointer = {clientX: (p.x + 1) * 400, clientY: (1 - p.y) * 250};
    for (const event of [pointer, {touches: [pointer]}]) {
        elevationAngle = NaN;
        moveByMouse(event);
        assert.ok(Math.abs(elevationAngle - angle) < 1e-6, angle + ' became ' + elevationAngle);
    }
}
""")
