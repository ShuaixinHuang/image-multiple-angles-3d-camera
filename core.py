"""
core.py — 共享核心逻辑（中英文版共用）

包含：
- 相机参数映射表（送给模型的 prompt 始终是英文）
- 工具函数：prompt 构建、图像转 base64、尺寸自适应
- API 调用：DashScope qwen-image-edit-plus
- CameraControl3D：基于 Three.js 的 3D 相机控制器
- 全局 CSS 与 Three.js head 注入

本文件不含任何界面文案，界面文案由 app_zh.py / app_en.py 提供。
"""

import os
import base64
import random
import tempfile
import shutil
import urllib.request
from dataclasses import dataclass
from io import BytesIO

import gradio as gr
import numpy as np
from PIL import Image, ImageOps

import dashscope
from dashscope import MultiModalConversation

from generation_recipes import MODEL, make_recipe, valid_size
from camera_geometry import (
    AZIMUTH_MAP, ELEVATION_MAP, DISTANCE_MAP,
    snap_to_nearest, build_camera_prompt, camera_math_js,
)

# DashScope 服务地址
dashscope.base_http_api_url = 'https://dashscope.aliyuncs.com/api/v1'

MAX_SEED = np.iinfo(np.int32).max

# —— 快捷预设（azimuth, elevation, distance）——
PRESETS = [
    ("front", 0, 0, 1.0),
    ("right", 90, 0, 1.0),
    ("back", 180, 0, 1.0),
    ("left", 270, 0, 1.0),
    ("aerial", 0, 60, 1.0),
    ("closeup", 0, 0, 0.6),
]

# key → (az, el, dist) 反查表
PRESET_MAP = {key: (az, el, dist) for key, az, el, dist in PRESETS}


def _display_image(image):
    if image.getexif().get(274, 1) in range(2, 9):
        return ImageOps.exif_transpose(image)
    return image


def image_to_base64_url(image: Image.Image) -> str:
    buffered = BytesIO()
    image.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return f"data:image/png;base64,{img_str}"


def update_dimensions_on_upload(image):
    """根据上传图片的宽高比，自动给出 8 的倍数的目标尺寸。"""
    if image is None:
        return "1024*1024"
    original_width, original_height = image.size
    if image.getexif().get(274) in (5, 6, 7, 8):
        original_width, original_height = original_height, original_width
    if original_width > original_height:
        new_width = 1024
        new_height = int(1024 * (original_height / original_width))
    else:
        new_height = 1024
        new_width = int(1024 * (original_width / original_height))
    new_width = max(8, (new_width // 8) * 8)
    new_height = max(8, (new_height // 8) * 8)
    return f"{new_width}*{new_height}"


@dataclass(frozen=True, repr=False)
class _PreparedEdit:
    """同一次生成共享的输入。图片和密钥只保留到本次调用结束。"""
    api_key: str
    image_url: str
    size: str
    negative_prompt: str
    fixed_seed: int | None


def validate_generation_settings(seed, randomize_seed, size):
    if not valid_size(size):
        raise gr.Error("INVALID_SIZE")
    if not randomize_seed and (
        isinstance(seed, bool) or not isinstance(seed, (int, float))
        or not 0 <= seed <= MAX_SEED or int(seed) != seed
    ):
        raise gr.Error("INVALID_SEED")


def _prepare_edit(image, seed, randomize_seed, size, negative_prompt):
    api_key = os.environ.get("DASHSCOPE_API_KEY", "").strip()
    if not api_key:
        raise gr.Error("API_ERROR:MISSING_KEY:Missing DASHSCOPE_API_KEY")

    if isinstance(image, Image.Image):
        rgb = _display_image(image).convert("RGB")
    else:
        with Image.open(image) as source:
            rgb = _display_image(source).convert("RGB")
    return _PreparedEdit(
        api_key=api_key, image_url=image_to_base64_url(rgb), size=size,
        negative_prompt=negative_prompt or " ", fixed_seed=None if randomize_seed else int(seed),
    )


def _generate_view(edit: _PreparedEdit, prompt: str):
    seed = random.randint(0, MAX_SEED) if edit.fixed_seed is None else edit.fixed_seed
    messages = [
        {
            "role": "user",
            "content": [
                {"image": edit.image_url},
                {"text": prompt},
            ],
        }
    ]

    try:
        response = MultiModalConversation.call(
            api_key=edit.api_key,
            model=MODEL,
            messages=messages,
            stream=False,
            n=1,
            watermark=False,
            negative_prompt=edit.negative_prompt,
            prompt_extend=True,
            size=edit.size,
            seed=seed,
        )
        if response.status_code == 200:
            choices = getattr(response.output, "choices", None) or []
            for choice in choices:
                for block in choice.message.content or []:
                    if isinstance(block, dict):
                        image_url = block.get("image")
                        if isinstance(image_url, str) and image_url.strip():
                            return image_url, seed
            raise gr.Error("NO_OUTPUT_IMAGE")
        raise gr.Error(f"API_ERROR:{response.code}:{response.message}")
    except gr.Error:
        raise
    except Exception as e:
        raise gr.Error(f"CALL_FAILED:{e}")


def _infer_dashscope(
    image,
    azimuth: float = 0.0,
    elevation: float = 0.0,
    distance: float = 1.0,
    seed: int = 0,
    randomize_seed: bool = True,
    size: str = "1024*1024",
    negative_prompt: str = " ",
):
    """调用 DashScope 的 qwen-image-edit-plus 生成新视角图像。"""
    if image is None:
        raise gr.Error("IMAGE_REQUIRED")
    prompt = build_camera_prompt(azimuth, elevation, distance)
    validate_generation_settings(seed, randomize_seed, size)
    edit = _prepare_edit(image, seed, randomize_seed, size, negative_prompt)
    url, actual_seed = _generate_view(edit, prompt)
    return url, actual_seed, prompt


# Replace this binding to use a custom backend for both single and batch generation.
infer_camera_edit = _infer_dashscope


def batch_infer_camera_edit(
    image,
    preset_keys,
    seed: int = 0,
    randomize_seed: bool = True,
    size: str = "1024*1024",
    negative_prompt: str = " ",
    *,
    include_recipes: bool = False,
    on_partial_error=None,
):
    """批量生成多个视角的图像。

    返回: (results, final_seed)，include_recipes=True 时附加每张图的参数记录。
      results = [(image_or_url, preset_key), ...]
    """
    if image is None:
        raise gr.Error("IMAGE_REQUIRED")
    # Validate and execute the same snapshot, even for a one-shot iterable.
    preset_keys = tuple(preset_keys) if preset_keys is not None else ()
    if not preset_keys:
        raise gr.Error("NO_PRESET")
    if any(key not in PRESET_MAP for key in preset_keys):
        raise gr.Error("NO_PRESET")

    validate_generation_settings(seed, randomize_seed, size)
    # Select once per batch. Only the built-in backend needs credentials and PNG encoding.
    infer = infer_camera_edit
    edit = None
    if infer is _infer_dashscope:
        edit = _prepare_edit(image, seed, randomize_seed, size, negative_prompt)
    results = []
    recipes = []
    current_seed = seed
    progress = gr.Progress()
    for key in preset_keys:
        az, el, dist = PRESET_MAP[key]
        position = f"{len(results) + 1}/{len(preset_keys)}"
        progress((len(results), len(preset_keys)), desc=f"{position} · {az}° / {el}° / ×{dist:g}")
        try:
            if edit is not None:
                prompt = build_camera_prompt(az, el, dist)
                result, current_seed = _generate_view(edit, prompt)
            else:
                result, current_seed, prompt = infer(
                    image, az, el, dist, seed, randomize_seed, size, negative_prompt
                )
        except gr.Error as exc:
            # Keep the default exception contract for non-UI callers.
            if not results or on_partial_error is None:
                raise
            on_partial_error(key, len(results), exc)
            break
        results.append((result, key))
        recipes.append(make_recipe(az, el, dist, current_seed, size, negative_prompt, prompt))
    if len(results) == len(preset_keys):
        progress(1.0)
    if include_recipes:
        return results, current_seed, recipes
    return results, current_seed


def download_image_to_temp(url, prefix="result"):
    """把远端结果图下载到本地临时文件，供 gr.File 下载。失败返回 None。"""
    if not url:
        return None
    path = None
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            with tempfile.NamedTemporaryFile(suffix=".png", prefix=f"{prefix}_", delete=False) as f:
                path = f.name
                # HTTPResponse.read(size) can return EOF without raising IncompleteRead.
                expected = getattr(r, "length", None)
                shutil.copyfileobj(r, f)
                if isinstance(expected, int) and f.tell() != expected:
                    raise OSError("Incomplete image download")
        return path
    except Exception:
        if path is not None:
            try:
                os.unlink(path)
            except OSError:
                pass
        return None


# ====================== 3D 相机控制器 ======================

# Three.js r128 CDN
THREE_JS_HEAD = '<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>'

# 3D 控件初始化 JS（无界面文案，纯交互逻辑）
CAMERA_3D_JS = r"""
(() => {
    const wrapper = element.querySelector('#camera-control-wrapper');
    const promptOverlay = element.querySelector('#prompt-overlay');
    const angleReadout = element.querySelector('#angle-readout');

    function showFallback() {
        wrapper.setAttribute('role', 'status');
        wrapper.textContent = props.fallbackText;
        wrapper.style.cssText = 'padding: 12px; line-height: 1.5;';
    }

    const deadline = Date.now() + 8000;
    const initScene = () => {
        if (typeof THREE === 'undefined') {
            if (!wrapper.isConnected) return;
            if (Date.now() >= deadline) showFallback();
            else setTimeout(initScene, 100);
            return;
        }

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0x1a1a1a);

        const camera = new THREE.PerspectiveCamera(50, wrapper.clientWidth / wrapper.clientHeight, 0.1, 1000);
        camera.position.set(4.5, 3, 4.5);
        camera.lookAt(0, 0.75, 0);

        let renderer;
        try {
            renderer = new THREE.WebGLRenderer({ antialias: true });
        } catch (error) {
            console.warn('Camera preview unavailable', error);
            showFallback();
            return;
        }
        renderer.setSize(wrapper.clientWidth, wrapper.clientHeight);
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        wrapper.insertBefore(renderer.domElement, promptOverlay);

        scene.add(new THREE.AmbientLight(0xffffff, 0.6));
        const dirLight = new THREE.DirectionalLight(0xffffff, 0.6);
        dirLight.position.set(5, 10, 5);
        scene.add(dirLight);

        scene.add(new THREE.GridHelper(8, 16, 0x333333, 0x222222));

        const CENTER = new THREE.Vector3(0, 0.75, 0);
        const BASE_DISTANCE = 1.6;
        const AZIMUTH_RADIUS = 2.4;
        const ELEVATION_RADIUS = 1.8;

        let azimuthAngle = props.value?.azimuth || 0;
        let elevationAngle = props.value?.elevation || 0;
        let distanceFactor = props.value?.distance || 1.0;

        // CAMERA_GEOMETRY

        function createPlaceholderTexture() {
            const canvas = document.createElement('canvas');
            canvas.width = 256; canvas.height = 256;
            const ctx = canvas.getContext('2d');
            ctx.fillStyle = '#3a3a4a'; ctx.fillRect(0, 0, 256, 256);
            ctx.fillStyle = '#ffcc99';
            ctx.beginPath(); ctx.arc(128, 128, 80, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = '#333';
            ctx.beginPath(); ctx.arc(100, 110, 10, 0, Math.PI * 2); ctx.arc(156, 110, 10, 0, Math.PI * 2); ctx.fill();
            ctx.strokeStyle = '#333'; ctx.lineWidth = 3;
            ctx.beginPath(); ctx.arc(128, 130, 35, 0.2, Math.PI - 0.2); ctx.stroke();
            return new THREE.CanvasTexture(canvas);
        }

        const planeMaterial = new THREE.MeshBasicMaterial({ map: createPlaceholderTexture(), side: THREE.DoubleSide });
        const targetPlane = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 1.2), planeMaterial);
        targetPlane.position.copy(CENTER);
        scene.add(targetPlane);

        let textureRequest = 0;
        function replaceTexture(texture, width, height) {
            planeMaterial.map.dispose();
            planeMaterial.map = texture;
            planeMaterial.needsUpdate = true;
            targetPlane.geometry.dispose();
            targetPlane.geometry = new THREE.PlaneGeometry(width, height);
        }

        function updateTextureFromUrl(url) {
            const request = ++textureRequest;
            if (!url) {
                replaceTexture(createPlaceholderTexture(), 1.2, 1.2);
                return;
            }
            const loader = new THREE.TextureLoader();
            loader.crossOrigin = 'anonymous';
            loader.load(url, (texture) => {
                if (request !== textureRequest) {
                    texture.dispose();
                    return;
                }
                texture.minFilter = THREE.LinearFilter;
                texture.magFilter = THREE.LinearFilter;
                const img = texture.image;
                if (img && img.width && img.height) {
                    const aspect = img.width / img.height;
                    const maxSize = 1.5;
                    let planeWidth, planeHeight;
                    if (aspect > 1) { planeWidth = maxSize; planeHeight = maxSize / aspect; }
                    else { planeHeight = maxSize; planeWidth = maxSize * aspect; }
                    replaceTexture(texture, planeWidth, planeHeight);
                } else {
                    texture.dispose();
                }
            }, undefined, (err) => console.error('Failed to load texture:', err));
        }

        if (props.imageUrl) updateTextureFromUrl(props.imageUrl);

        const cameraGroup = new THREE.Group();
        // 机身（蓝色金属质感）
        const bodyMat = new THREE.MeshStandardMaterial({ color: 0x4a7ab8, metalness: 0.5, roughness: 0.4 });
        const body = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.26, 0.42), bodyMat);
        cameraGroup.add(body);
        // 镜头筒（银色）
        const lensMat = new THREE.MeshStandardMaterial({ color: 0x9aa0a6, metalness: 0.85, roughness: 0.2 });
        const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.12, 0.24, 28), lensMat);
        lens.rotation.x = Math.PI / 2;
        lens.position.z = 0.3;
        cameraGroup.add(lens);
        // 镜头前端玻璃（黑色反光）
        const lensGlass = new THREE.Mesh(
            new THREE.CylinderGeometry(0.085, 0.085, 0.02, 28),
            new THREE.MeshStandardMaterial({ color: 0x0a0a0a, metalness: 0.95, roughness: 0.08 })
        );
        lensGlass.rotation.x = Math.PI / 2;
        lensGlass.position.z = 0.42;
        cameraGroup.add(lensGlass);
        // 镜头变焦环（深色细环）
        const zoomRing = new THREE.Mesh(
            new THREE.CylinderGeometry(0.105, 0.105, 0.05, 28),
            new THREE.MeshStandardMaterial({ color: 0x1a1a1a, metalness: 0.7, roughness: 0.4 })
        );
        zoomRing.rotation.x = Math.PI / 2;
        zoomRing.position.z = 0.24;
        cameraGroup.add(zoomRing);
        // 取景器顶部突起
        const viewfinder = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.07, 0.12), bodyMat);
        viewfinder.position.set(0, 0.165, -0.06);
        cameraGroup.add(viewfinder);
        // 快门按钮（金色小圆柱）
        const shutter = new THREE.Mesh(
            new THREE.CylinderGeometry(0.028, 0.028, 0.022, 16),
            new THREE.MeshStandardMaterial({ color: 0xd4a543, metalness: 0.9, roughness: 0.15 })
        );
        shutter.rotation.x = Math.PI / 2;
        shutter.position.set(0.14, 0.15, -0.12);
        cameraGroup.add(shutter);
        // 闪光灯（白色发光小块）
        const flash = new THREE.Mesh(
            new THREE.BoxGeometry(0.07, 0.035, 0.02),
            new THREE.MeshStandardMaterial({ color: 0xf5f5f5, emissive: 0xfff4d6, emissiveIntensity: 0.35 })
        );
        flash.position.set(-0.13, 0.148, -0.2);
        cameraGroup.add(flash);
        // 右侧握把（凸起，便于握持感）
        const grip = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.24, 0.4), bodyMat);
        grip.position.set(0.21, -0.01, 0);
        cameraGroup.add(grip);
        // 模式拨盘（顶部圆形）
        const dial = new THREE.Mesh(
            new THREE.CylinderGeometry(0.045, 0.045, 0.02, 20),
            new THREE.MeshStandardMaterial({ color: 0x4a4a52, metalness: 0.6, roughness: 0.35 })
        );
        dial.rotation.x = Math.PI / 2;
        dial.position.set(-0.13, 0.15, -0.12);
        cameraGroup.add(dial);
        scene.add(cameraGroup);

        const azimuthRing = new THREE.Mesh(
            new THREE.TorusGeometry(AZIMUTH_RADIUS, 0.04, 16, 64),
            new THREE.MeshStandardMaterial({ color: 0x00ff88, emissive: 0x00ff88, emissiveIntensity: 0.3 })
        );
        azimuthRing.rotation.x = Math.PI / 2;
        azimuthRing.position.y = 0.05;
        scene.add(azimuthRing);

        const azimuthHandle = new THREE.Mesh(
            new THREE.SphereGeometry(0.18, 16, 16),
            new THREE.MeshStandardMaterial({ color: 0x00ff88, emissive: 0x00ff88, emissiveIntensity: 0.5 })
        );
        azimuthHandle.userData.type = 'azimuth';
        scene.add(azimuthHandle);

        const arcPoints = [];
        for (let i = 0; i <= 32; i++) {
            const angle = THREE.MathUtils.degToRad(-30 + (90 * i / 32));
            arcPoints.push(new THREE.Vector3(-0.8, ELEVATION_RADIUS * Math.sin(angle) + CENTER.y, ELEVATION_RADIUS * Math.cos(angle)));
        }
        const arcCurve = new THREE.CatmullRomCurve3(arcPoints);
        const elevationArc = new THREE.Mesh(
            new THREE.TubeGeometry(arcCurve, 32, 0.04, 8, false),
            new THREE.MeshStandardMaterial({ color: 0xff69b4, emissive: 0xff69b4, emissiveIntensity: 0.3 })
        );
        scene.add(elevationArc);

        const elevationHandle = new THREE.Mesh(
            new THREE.SphereGeometry(0.18, 16, 16),
            new THREE.MeshStandardMaterial({ color: 0xff69b4, emissive: 0xff69b4, emissiveIntensity: 0.5 })
        );
        elevationHandle.userData.type = 'elevation';
        scene.add(elevationHandle);

        const distanceLineGeo = new THREE.BufferGeometry();
        const distanceLine = new THREE.Line(distanceLineGeo, new THREE.LineBasicMaterial({ color: 0xffa500 }));
        scene.add(distanceLine);

        function updatePositions() {
            const distance = BASE_DISTANCE * distanceFactor;
            const azRad = THREE.MathUtils.degToRad(azimuthAngle);
            const elRad = THREE.MathUtils.degToRad(elevationAngle);
            const camX = distance * Math.sin(azRad) * Math.cos(elRad);
            const camY = distance * Math.sin(elRad) + CENTER.y;
            const camZ = distance * Math.cos(azRad) * Math.cos(elRad);
            cameraGroup.position.set(camX, camY, camZ);
            cameraGroup.lookAt(CENTER);
            azimuthHandle.position.set(AZIMUTH_RADIUS * Math.sin(azRad), 0.05, AZIMUTH_RADIUS * Math.cos(azRad));
            elevationHandle.position.set(-0.8, ELEVATION_RADIUS * Math.sin(elRad) + CENTER.y, ELEVATION_RADIUS * Math.cos(elRad));
            distanceLineGeo.setFromPoints([cameraGroup.position.clone(), CENTER.clone()]);
            const azSnap = snapAzimuth(azimuthAngle);
            const elSnap = snapToNearest(elevationAngle, elevationSteps);
            const prompt = '<sks> ' + azimuthNames[azSnap] + ' ' + elevationNames[String(elSnap)] + ' ' + distanceNameOf(distanceFactor);
            if (promptOverlay) promptOverlay.textContent = prompt;
            if (angleReadout) {
                const [az, el, dist] = props.readoutLabels || ['Az', 'El', 'D'];
                angleReadout.textContent =
                    az + ' ' + Math.round(azimuthAngle) + '°  ' + el + ' ' + Math.round(elevationAngle) + '°  ' + dist + ' ' + distanceFactor.toFixed(2);
            }
        }

        function updatePropsAndTrigger() {
            const azSnap = snapAzimuth(azimuthAngle);
            const elSnap = snapToNearest(elevationAngle, elevationSteps);
            props.value = { azimuth: azSnap, elevation: elSnap, distance: distanceFactor };
            // Do not replay our own change over a subsequent drag on the next poll.
            lastValue = JSON.stringify(props.value);
            trigger('change', props.value);
        }

        const raycaster = new THREE.Raycaster();
        const mouse = new THREE.Vector2();
        let isDragging = false;
        let dragTarget = null;
        let dragStartMouse = new THREE.Vector2();
        let dragStartDistance = 1.0;
        const intersection = new THREE.Vector3();
        const canvas = renderer.domElement;
        canvas.tabIndex = 0;
        canvas.setAttribute('aria-label', props.keyboardHelp);
        let snapFrame = null;
        function cancelSnap() {
            if (snapFrame !== null) cancelAnimationFrame(snapFrame);
            snapFrame = null;
        }

        function pickHandle(e) {
            const rect = canvas.getBoundingClientRect();
            const cx = e.clientX !== undefined ? e.clientX : e.touches[0].clientX;
            const cy = e.clientY !== undefined ? e.clientY : e.touches[0].clientY;
            mouse.x = ((cx - rect.left) / rect.width) * 2 - 1;
            mouse.y = -((cy - rect.top) / rect.height) * 2 + 1;
            raycaster.setFromCamera(mouse, camera);
            return raycaster.intersectObjects([azimuthHandle, elevationHandle]);
        }

        function moveByMouse(e) {
            const rect = canvas.getBoundingClientRect();
            const cx = e.clientX !== undefined ? e.clientX : e.touches[0].clientX;
            const cy = e.clientY !== undefined ? e.clientY : e.touches[0].clientY;
            mouse.x = ((cx - rect.left) / rect.width) * 2 - 1;
            mouse.y = -((cy - rect.top) / rect.height) * 2 + 1;
            if (isDragging && dragTarget) {
                raycaster.setFromCamera(mouse, camera);
                if (dragTarget.userData.type === 'azimuth') {
                    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.05);
                    if (raycaster.ray.intersectPlane(plane, intersection)) {
                        azimuthAngle = THREE.MathUtils.radToDeg(Math.atan2(intersection.x, intersection.z));
                        if (azimuthAngle < 0) azimuthAngle += 360;
                    }
                } else if (dragTarget.userData.type === 'elevation') {
                    // THREE.Plane uses normal.dot(point) + constant = 0.
                    const plane = new THREE.Plane(new THREE.Vector3(1, 0, 0), -elevationHandle.position.x);
                    if (raycaster.ray.intersectPlane(plane, intersection)) {
                        const relY = intersection.y - CENTER.y;
                        const relZ = intersection.z;
                        elevationAngle = THREE.MathUtils.clamp(THREE.MathUtils.radToDeg(Math.atan2(relY, relZ)), -30, 60);
                    }
                }
                updatePositions();
            } else {
                raycaster.setFromCamera(mouse, camera);
                const intersects = raycaster.intersectObjects([azimuthHandle, elevationHandle]);
                [azimuthHandle, elevationHandle].forEach(h => {
                    h.material.emissiveIntensity = 0.5; h.scale.setScalar(1);
                });
                if (intersects.length > 0) {
                    intersects[0].object.material.emissiveIntensity = 0.8;
                    intersects[0].object.scale.setScalar(1.1);
                    canvas.style.cursor = 'grab';
                } else { canvas.style.cursor = 'default'; }
            }
        }

        canvas.addEventListener('mousedown', (e) => {
            const intersects = pickHandle(e);
            if (intersects.length > 0) {
                cancelSnap();
                isDragging = true;
                dragTarget = intersects[0].object;
                dragTarget.material.emissiveIntensity = 1.0;
                dragTarget.scale.setScalar(1.3);
                dragStartMouse.copy(mouse);
                dragStartDistance = distanceFactor;
                canvas.style.cursor = 'grabbing';
            }
        });
        canvas.addEventListener('mousemove', moveByMouse);
        const onMouseUp = () => {
            if (dragTarget) {
                dragTarget.material.emissiveIntensity = 0.5;
                dragTarget.scale.setScalar(1);
                const targetAz = snapAzimuth(azimuthAngle);
                const targetEl = snapToNearest(elevationAngle, elevationSteps);
                const startAz = azimuthAngle, startEl = elevationAngle;
                const startTime = Date.now();
                function animateSnap() {
                    const t = Math.min((Date.now() - startTime) / 200, 1);
                    const ease = 1 - Math.pow(1 - t, 3);
                    let azDiff = targetAz - startAz;
                    if (azDiff > 180) azDiff -= 360;
                    if (azDiff < -180) azDiff += 360;
                    azimuthAngle = startAz + azDiff * ease;
                    if (azimuthAngle < 0) azimuthAngle += 360;
                    if (azimuthAngle >= 360) azimuthAngle -= 360;
                    elevationAngle = startEl + (targetEl - startEl) * ease;
                    updatePositions();
                    if (t < 1) snapFrame = requestAnimationFrame(animateSnap);
                    else {
                        snapFrame = null;
                        updatePropsAndTrigger();
                    }
                }
                animateSnap();
            }
            isDragging = false; dragTarget = null; canvas.style.cursor = 'default';
        };
        canvas.addEventListener('mouseup', onMouseUp);
        canvas.addEventListener('mouseleave', onMouseUp);

        canvas.addEventListener('touchstart', (e) => {
            e.preventDefault();
            const intersects = pickHandle(e);
            if (intersects.length > 0) {
                cancelSnap();
                isDragging = true; dragTarget = intersects[0].object;
                dragTarget.material.emissiveIntensity = 1.0;
                dragTarget.scale.setScalar(1.3);
                dragStartMouse.copy(mouse);
                dragStartDistance = distanceFactor;
            }
        }, { passive: false });
        canvas.addEventListener('touchmove', (e) => { e.preventDefault(); moveByMouse(e); }, { passive: false });
        canvas.addEventListener('touchend', (e) => { e.preventDefault(); onMouseUp(); }, { passive: false });
        canvas.addEventListener('touchcancel', (e) => { e.preventDefault(); onMouseUp(); }, { passive: false });

        canvas.addEventListener('keydown', (event) => {
            if (isDragging || event.ctrlKey || event.metaKey || event.altKey) return;
            let az = snapAzimuth(azimuthAngle);
            let el = snapToNearest(elevationAngle, elevationSteps);
            let dist = distanceFactor;
            switch (event.key) {
                case 'ArrowLeft': az = (az + 315) % 360; break;
                case 'ArrowRight': az = (az + 45) % 360; break;
                case 'ArrowUp': el = Math.min(60, el + 30); break;
                case 'ArrowDown': el = Math.max(-30, el - 30); break;
                case '+': case '=': dist = Math.max(0.6, dist - 0.05); break;
                case '-': dist = Math.min(1.8, dist + 0.05); break;
                case 'Home': az = 0; el = 0; dist = 1; break;
                default: return;
            }
            event.preventDefault();
            cancelSnap();
            azimuthAngle = az;
            elevationAngle = el;
            distanceFactor = Math.round(dist * 100) / 100;
            updatePositions();
            updatePropsAndTrigger();
        });

        updatePositions();

        let frame;
        function render() {
            frame = requestAnimationFrame(render);
            if (wrapper.clientWidth && wrapper.clientHeight) renderer.render(scene, camera);
        }
        render();

        const resize = new ResizeObserver(() => {
            if (!wrapper.clientWidth || !wrapper.clientHeight) return;
            camera.aspect = wrapper.clientWidth / wrapper.clientHeight;
            camera.updateProjectionMatrix();
            renderer.setSize(wrapper.clientWidth, wrapper.clientHeight);
        });
        resize.observe(wrapper);

        wrapper._updateFromProps = (newVal) => {
            if (newVal && typeof newVal === 'object') {
                cancelSnap();
                azimuthAngle = newVal.azimuth ?? azimuthAngle;
                elevationAngle = newVal.elevation ?? elevationAngle;
                distanceFactor = newVal.distance ?? distanceFactor;
                updatePositions();
            }
        };
        wrapper._updateTexture = updateTextureFromUrl;
        wrapper._resetCamera = () => {
            cancelSnap();
            azimuthAngle = 0; elevationAngle = 0; distanceFactor = 1.0;
            updatePositions();
            updatePropsAndTrigger();
        };

        let lastImageUrl = props.imageUrl;
        let lastValue = JSON.stringify(props.value);
        const poll = setInterval(() => {
            if (!wrapper.isConnected || !wrapper.contains(canvas)) {
                clearInterval(poll);
                cancelAnimationFrame(frame);
                cancelSnap();
                textureRequest++;
                resize.disconnect();
                const resources = new Set();
                scene.traverse(object => {
                    if (object.geometry) resources.add(object.geometry);
                    for (const material of [object.material].flat()) {
                        if (!material) continue;
                        resources.add(material);
                        if (material.map) resources.add(material.map);
                    }
                });
                resources.forEach(resource => resource.dispose());
                renderer.dispose();
                return;
            }
            if (props.imageUrl !== lastImageUrl) {
                lastImageUrl = props.imageUrl;
                updateTextureFromUrl(props.imageUrl);
            }
            const currentValue = JSON.stringify(props.value);
            if (currentValue !== lastValue) {
                lastValue = currentValue;
                wrapper._updateFromProps(props.value);
            }
        }, 100);
    };
    initScene();
})();
"""


CAMERA_3D_JS = CAMERA_3D_JS.replace("// CAMERA_GEOMETRY", camera_math_js())

def build_camera_3d_html_template():
    """3D 控件的 HTML 模板（含 prompt 浮层 + 角度读数）。"""
    return """
    <div id="camera-control-wrapper" style="width: 100%; height: 450px; position: relative; background: #1a1a1a; border-radius: 12px; overflow: hidden;">
        <div id="angle-readout" style="position: absolute; top: 10px; left: 10px; background: rgba(0,0,0,0.7); padding: 6px 10px; border-radius: 6px; font-family: monospace; font-size: 11px; color: #aaa; pointer-events: none; z-index: 10;">Az 0°  El 0°  D 1.00</div>
        <div id="prompt-overlay" style="position: absolute; bottom: 10px; left: 50%; transform: translateX(-50%); background: rgba(0,0,0,0.8); padding: 8px 16px; border-radius: 8px; font-family: monospace; font-size: 12px; color: #00ff88; box-sizing: border-box; width: max-content; max-width: calc(100% - 20px); overflow-wrap: anywhere; text-align: center; pointer-events: none; z-index: 10;"></div>
    </div>
    """


class CameraControl3D(gr.HTML):
    """基于 Three.js 的 3D 相机控制器组件。"""

    def __init__(self, value=None, imageUrl=None, fallbackText="WebGL unavailable", **kwargs):
        if value is None:
            value = {"azimuth": 0, "elevation": 0, "distance": 1.0}
        super().__init__(
            value=value,
            html_template=build_camera_3d_html_template(),
            js_on_load=CAMERA_3D_JS,
            imageUrl=imageUrl,
            fallbackText=fallbackText,
            **kwargs
        )


# ====================== 全局样式 ======================
BASE_CSS = """
#col-container { max-width: 1280px; margin: 0 auto; }
.dark .progress-text { color: white !important; }
#camera-3d-control { min-height: 450px; }
#camera-control-wrapper canvas:focus-visible { outline: 3px solid #79c8ff; outline-offset: -4px; }
#camera-3d-control:has(#camera-control-wrapper[role="status"]) { min-height: 0; }
.slider-row { display: flex; gap: 10px; align-items: center; }
.preset-btn { min-width: 80px !important; }
.hero-title { text-align: center; padding: 12px 0 4px; }
.hero-badges { text-align: center; margin-bottom: 8px; }
.badge { display: inline-block; padding: 4px 10px; border-radius: 999px; font-size: 12px; margin: 0 4px; }
.badge-blue { background: #e0ecff; color: #1a4fa0; }
.badge-green { background: #e3f7e8; color: #137a3b; }
.badge-purple { background: #f0e7ff; color: #5a2da0; }
.dark .badge-blue { background: #1a2f50; color: #7eb0ff; }
.dark .badge-green { background: #1a3a26; color: #6ee39a; }
.dark .badge-purple { background: #2e1a4a; color: #c89dff; }
.foot-note { text-align: center; color: #888; font-size: 12px; margin-top: 16px; }
.info-card { background: rgba(0, 116, 217, 0.06); border: 1px solid rgba(0, 116, 217, 0.2); border-radius: 8px; padding: 10px 14px !important; font-size: 13px; line-height: 1.6; flex: 1; overflow: auto; max-height: 130px; }
.dark .info-card { background: rgba(100, 160, 255, 0.08); border-color: rgba(100, 160, 255, 0.25); }
"""


def combined_css():
    return BASE_CSS + ' .fillable{max-width: 1280px !important} footer{display:none !important}'


def image_to_data_url(image):
    """供 sync_3d_image 使用的工具：PIL 图 → data URL。"""
    if image is None:
        return None
    return image_to_base64_url(_display_image(image))
