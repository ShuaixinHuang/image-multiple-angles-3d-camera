<br />

<div align="center">

<img src="2.png" width="860" alt="3D Camera Control Demo" />

# 🎬 3D Camera Control · Multi-Angle Image Generation

**一键生成任意相机视角的图像 · 中文 / English / 日本語**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Gradio](https://img.shields.io/badge/Gradio-6.31+-FF7100?logo=gradio&logoColor=white)](https://www.gradio.app/)
[![Three.js](https://img.shields.io/badge/Three.js-r128-000000?logo=threedotjs&logoColor=white)](https://threejs.org/)
[![License](https://img.shields.io/badge/License-MIT-22A75B?logo=opensourceinitiative&logoColor=white)](LICENSE)

</div>

---

> 🎯 通过 **3D 交互控件**或**滑块**调整相机方位角 / 仰角 / 距离，一键生成对应视角的新图像。
> 基于 Three.js 构建，可在启动时选择中文、英文或日文界面，默认接入 Qwen-Image-Edit-Plus 后端。

> 💡 **可替换后端 / Pluggable Backend**
> 单张和批量生成共用 [`core.infer_camera_edit`](core.py)。启动前替换它即可接入其他图像编辑模型。
> Both single and batch generation use `core.infer_camera_edit`. Set it once before launching the UI.
> ⚠️ 基于视角 prompt 的精确角度控制是 Qwen-Image-Edit-Plus 的特色能力，其他模型可能无法精确还原指定视角。

## 📑 目录 / Table of Contents

| 中文 | English |
|:----:|:-------:|
| [🌱 项目缘起](#-项目缘起--origin) | [🌱 Origin](#-项目缘起--origin) |
| [✨ 功能特点](#-功能特点--features) | [✨ Features](#-功能特点--features) |
| [🎮 相机参数](#-相机参数--camera-parameters) | [🎮 Camera Parameters](#-相机参数--camera-parameters) |
| [🚀 快速开始](#-快速开始--quick-start) | [🚀 Quick Start](#-快速开始--quick-start) |
| [📝 使用方法](#-使用方法--usage) | [📝 Usage](#-使用方法--usage) |
| [🖼️ 效果展示](#️-效果展示--demo) | [🖼️ Demo](#️-效果展示--demo) |
| [📦 项目结构](#-项目结构--project-structure) | [📦 Structure](#-项目结构--project-structure) |
| [🗂️ 架构说明](#️-架构说明--architecture) | [🗂️ Architecture](#️-架构说明--architecture) |
| [❓ FAQ](#-faq) | [❓ FAQ](#-faq) |
| [贡献指南](CONTRIBUTING.md) | [Contributing](CONTRIBUTING.md) |
| [MIT 许可证](LICENSE) | [MIT License](LICENSE) |

---

## 🌱 项目缘起 / Origin

市面上已有 AI 相机视角转换产品（如 阿里的 **MultipleAngles**），却往往设有付费门槛。

<img src="3.png" width="600" alt="MultipleAngles 定价方案 / Pricing" />

我们相信，**好的技术不该被价格挡在门外**。这个项目由此而来——基于官方免费 API 额度，复现了同样的 3D 相机视角控制与多角度生成能力。代码透明，自由部署，人人可用。

<details>
<summary>📖 English</summary>

AI camera viewpoint conversion products (e.g. MultipleAngles) already exist — but they often sit behind a paywall.

We believe **great technology shouldn't be gated by price**. That's why this project exists: built on the official free API quota, it reproduces the same 3D camera viewpoint control and multi-angle generation. Transparent code, self-hostable, free for everyone.

</details>

---

## ✨ 功能特点 / Features

<table>
<tr>
<td width="50%" valign="top">

### 🎮 3D 交互控制
Three.js 构建的相机控制器，拖拽彩色手柄即可调整视角，相机模型沿轨道实时飞行。

**3D Interactive Control** — Three.js camera widget with draggable handles.

</td>
<td width="50%" valign="top">

### 🎯 8×4 视角组合
8 个方位角 × 4 个仰角，距离连续可调（步长 0.05），覆盖常用拍摄角度。

**8×4 View Combos** — 8 azimuths × 4 elevations, continuous distance.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### ⚡ 快捷预设
一键切换前视 / 右视 / 后视 / 左视 / 俯视 / 特写六种常用视角。

**Quick Presets** — One-click Front / Right / Back / Left / Aerial / Close-up.

</td>
<td width="50%" valign="top">

### 🔄 实时预览
上传图片后在 3D 视图中实时贴图，所见即所得。

**Live Preview** — Uploaded image is textured onto the 3D plane in real time.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🌐 中文 / English / 日本語
启动时用 `zh`、`en` 或 `ja` 选择语言。发送给模型的相机提示词保持英文。

**Languages** — Choose Chinese, English or Japanese at launch. Camera prompts stay in English.

</td>
<td width="50%" valign="top">

### 📚 历史画廊
选择本次会话的记录，复用参数、删除单张结果，或将图片和参数打包下载。

**History Gallery** — Reuse settings, remove a result or export the session as a ZIP.

</td>
</tr>
<tr>
<td width="50%" valign="top">

### 🔀 批量生成
预览调用次数和顺序，查看逐张进度，中断后可手动补生成未完成的视角。

**Batch Generation** — Preview the request count and order, track progress and resume unfinished views.

</td>
<td width="50%" valign="top">

### 📦 开箱即用
API 模式无需 GPU，仅 3 个 pip 包即可启动；可调种子与负向提示词便于复现。

**Out-of-the-box** — No GPU, 3 pip packages; adjustable seed & negative prompt.

</td>
</tr>
</table>

### 相机控制一致性 / Consistent camera controls

前端预览与 API 提示词共用相机参数定义。方位角按圆周距离吸附，350° 会回到 0° 前视；距离景别按同一组 0.6 / 1.0 / 1.8 参考点选择，避免预览为远景、生成却是中景。
The browser preview and API prompt share camera definitions. Azimuth snaps around the full circle (350° → 0° front view), and both use the same 0.6 / 1.0 / 1.8 shot-distance reference points.

## 🎮 相机参数 / Camera Parameters

| 参数 / Param | 范围 / Range | 说明 / Description |
|:---:|:---|:---|
| **方位角 Azimuth** | `0° 45° 90° 135° 180° 225° 270° 315°` | 水平旋转方向 / Horizontal rotation |
| **仰角 Elevation** | `-30° 0° 30° 60°` | 垂直拍摄角度（不支持正上/正下）/ Vertical angle |
| **距离 Distance** | `0.6 ~ 1.8` 连续（步长 0.05） | 镜头远近：特写 / 中景 / 远景 / Shot distance |

## 🚀 快速开始 / Quick Start

**Windows 一键安装 / One-click setup** · 双击 `run_zh.bat` 或 `run_en.bat`，首次运行自动安装依赖并打开浏览器。
Double-click either launcher to set up Python and open the app.

**Docker Compose** · `docker compose up -d --build` → [http://127.0.0.1:7860](http://127.0.0.1:7860)

两种方式都可无密钥预览。生成图片前请设置 `DASHSCOPE_API_KEY`，详见[部署指南 / Deployment guide](DEPLOYMENT.md)。
Both support preview without a key. Set `DASHSCOPE_API_KEY` before launch to generate images.

### 方式一：API 调用（推荐）✅

> 启动快、无需 GPU ｜ Fast startup, no GPU needed
> 需阿里云账号、按调用计费 ｜ Requires Alibaba Cloud account, pay-per-call

#### 步骤 / Steps

**1. 获取 API Key / Get your API Key**

访问 [阿里云百炼平台](https://help.aliyun.com/zh/model-studio/get-api-key) 注册并获取。
Register at [Alibaba Cloud Bailian](https://help.aliyun.com/zh/model-studio/get-api-key).

**2. 配置 API Key / Configure the Key**

启动前设置环境变量 `DASHSCOPE_API_KEY`，请勿将密钥写进源码或提交到仓库。
Set `DASHSCOPE_API_KEY` in the environment before launch. Keep keys out of source control.

```powershell
# Windows PowerShell
$env:DASHSCOPE_API_KEY = "your-api-key"
# Linux / macOS
export DASHSCOPE_API_KEY="your-api-key"
```

**3. 安装依赖 / Install dependencies**

```bash
python -X utf8 -m pip install -r requirements.txt
```

**4. 运行 / Run**

```bash
# 中文版 / Chinese UI
python app_zh.py

# 英文版 / English UI
python app_en.py

# 兼容入口 / Unified entry
python app.py            # → 中文
python app.py en         # → English
python app.py ja         # → 日本語
```

> Windows 用户可直接双击 `run_zh.bat`（中文）或 `run_en.bat`（英文）。
> Windows users can double-click `run_zh.bat` / `run_en.bat`.

**5. 访问 / Open**

浏览器打开 / Open browser at: **`http://127.0.0.1:7860`**

---

### 方式二：本地部署（可选）

> 本地推理不调用 DashScope。首次下载权重和加载 Three.js CDN 需要网络。
> Local inference skips DashScope. Initial model downloads and the Three.js CDN require a connection.

<details>
<summary><b>📖 展开查看本地部署步骤 / Expand for local deployment</b></summary>

**硬件要求 / Hardware**
- NVIDIA GPU（示例将整个模型加载到显存，显存不足时需另行配置卸载或量化）
- 约 56 GB 模型下载 / ~56 GB of weights. The example loads the full pipeline onto the GPU.

**步骤 / Steps**

1. 安装完整依赖：

```bash
python -X utf8 -m pip install -r requirements.txt
pip install gradio diffusers transformers accelerate peft safetensors sentencepiece torchvision
```

2. 将以下示例保存到项目根目录的 `app_local.py`，保留原有云端入口。
   Save this example as `app_local.py` next to [`app.py`](app.py).
   The backend receives the original image and returns the result, actual seed and prompt for each view.

```python
import random

import gradio as gr
import torch
from diffusers import QwenImageEditPlusPipeline
from PIL import Image

import core
import generation_recipes
from app import main

dtype = torch.bfloat16
device = "cuda" if torch.cuda.is_available() else "cpu"

pipe = QwenImageEditPlusPipeline.from_pretrained(
    "Qwen/Qwen-Image-Edit-2511", torch_dtype=dtype
).to(device)

pipe.load_lora_weights(
    "lightx2v/Qwen-Image-Edit-2511-Lightning",
    weight_name="Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors",
    adapter_name="lightning",
)
pipe.load_lora_weights(
    "fal/Qwen-Image-Edit-2511-Multiple-Angles-LoRA",
    weight_name="qwen-image-edit-2511-multiple-angles-lora.safetensors",
    adapter_name="angles",
)
pipe.set_adapters(["lightning", "angles"], adapter_weights=[1.0, 1.0])


def infer_local(image, azimuth=0, elevation=0, distance=1.0, seed=0,
                randomize_seed=True, size="1024*1024", negative_prompt=" "):
    if image is None:
        raise gr.Error("IMAGE_REQUIRED")
    core.validate_generation_settings(seed, randomize_seed, size)
    prompt = core.build_camera_prompt(azimuth, elevation, distance)
    actual_seed = random.randint(0, core.MAX_SEED) if randomize_seed else int(seed)
    width, height = map(int, size.split("*"))
    try:
        if isinstance(image, Image.Image):
            rgb = image.convert("RGB")
        else:
            with Image.open(image) as source:
                rgb = source.convert("RGB")
        result = pipe(
            image=[rgb], prompt=prompt, negative_prompt=negative_prompt or " ",
            width=width, height=height, num_inference_steps=4, true_cfg_scale=1.0,
            generator=torch.Generator(device=device).manual_seed(actual_seed),
        ).images[0]
    except Exception as exc:
        raise gr.Error(f"CALL_FAILED:{exc}") from exc
    return result, actual_seed, prompt


if __name__ == "__main__":
    core.infer_camera_edit = infer_local
    generation_recipes.MODEL = "Qwen/Qwen-Image-Edit-2511"
    main()
```

3. 运行本地示例 / Run locally: `python app_local.py` (中文) / `python app_local.py en` (English).

此入口不需要 `DASHSCOPE_API_KEY`，即使已设置也不会自动回退到云端。原来的 `app.py`、`app_zh.py` 和 `app_en.py` 仍使用 DashScope。
The local entry point never falls back to DashScope, even if a key is present.
The original entry points still use DashScope.

</details>

## 📝 使用方法 / Usage

```
① 上传图片        ② 调整相机         ③ 生成          ④ 复现
 Upload image  →  Adjust camera  →  Generate  →  Reproduce
                  (3D / 预设 / 滑块)   点击 🚀          固定种子
```

**手柄颜色 / Handle Colors**

- 🟢 **绿色 Green** — 方位角 Azimuth（绕水平环拖拽 / drag along the horizontal ring）
- 🩷 **粉色 Pink** — 仰角 Elevation（沿弧线拖拽 / drag along the arc）

> 📌 距离通过下方滑块控制（连续微调，步长 0.05），不再使用 3D 手柄。
> Distance is controlled via the slider (continuous, step 0.05), not a 3D handle.

### 快捷操作 / Camera shortcuts

用 Tab 键聚焦 3D 预览后，左右键旋转 45°，上下键调整仰角 30°，`+` 和 `-` 调整距离，Home 恢复默认机位。展开「我的机位」可在当前会话保存、切换和移除自定义机位。预览加载失败时仍可使用滑块。

Tab to the 3D preview. Left/right rotate by 45°, up/down change elevation by 30°, `+` and `-` zoom in and out, and Home resets the pose. **My camera poses** saves angles and distance for this session. Sliders also work without the preview.

### 批量续作 / Resume a batch

勾选视角后先核对调用次数和顺序。若已有成功结果，随后某个视角失败，点击「仅补生成剩余…」会从失败的视角继续，沿用中断时的尺寸、种子模式和负向提示词。请保留同一张输入图。点击「开始新批次」会重新请求全部勾选项。超时的请求可能已计费，程序不会自动重试。

Check the planned calls before starting. If a view fails after earlier successes, **Resume remaining views** retries the failed view and proceeds in order using the original size, seed mode and negative prompt. Keep the same input image. **Start new batch** requests every checked view again. A timeout may already have incurred a charge, so retries are manual.

### 历史记录与导出 / History and export

从历史记录中选择一张图可回填参数，不会触发生成。原图需自行提供。打包时按从新到旧的顺序为每个结果生成同名 PNG 和 JSON。参数文件包含提示词，分享前请检查内容。请在临时图片链接过期前导出。清空历史也会丢弃待续作批次。

Select a history entry to restore settings without generating an image. Supply the original input separately. The ZIP pairs each PNG with a matching JSON file, newest first. Check the prompts before sharing and export before temporary links expire. Clearing history also discards the paused batch.

### 💾 保存与复用生成参数 / Save and reuse settings

单次或批量生成成功后，展开「保存 / 复用生成参数」，复制或下载 JSON。
记录包含每张图实际使用的种子、相机参数、尺寸、负向提示词和生成提示词；批量记录顺序与结果画廊一致。
下次上传同一张输入图片，将 JSON 粘贴回来，选择记录编号并点击「应用参数到控件」。
这一步只回填控件，不调用 API；种子随机化会自动关闭。确认后再点击生成。
新的成功生成会替换参数面板内容，请先保存需要保留的记录。

After a successful single or batch generation, expand **Save / Reuse Generation Settings**
and copy or download the JSON. Each entry records its actual seed, camera settings,
size, negative prompt and generated prompt, in gallery order. Upload the same input
image, paste the JSON, select an entry and click **Apply Settings to Controls**.
Applying does not call the API and disables seed randomization. Click Generate when ready.
Save records you need before another successful generation replaces the panel.

参数文件不包含 API Key、输入图片或临时结果地址。重新生成时提示词由相机参数重建。
固定种子现在会真正传给 API，但模型更新及服务端的概率性生成意味着结果不保证逐像素一致。
JSON excludes API keys, input images and temporary result URLs. Prompts are rebuilt
from camera settings. Seeds are sent to the API; model updates and probabilistic
generation mean identical pixels are not guaranteed.

开发验证（模拟 API 响应，不产生模型调用费用）/ Tests with mocked API responses:

```bash
python -m unittest discover -s tests -v
python benchmark_batch.py
```

DashScope 批量生成时，每张输入图只做一次 RGB 转换和 PNG、Base64 编码。每个视角仍独立调用模型。
`benchmark_batch.py` 使用仓库的 `1.png` 和六个预设，模拟接口响应。预热一轮后，报告九轮本地耗时的中位数。

Each DashScope batch encodes the input once and sends a separate request for each view.
The benchmark uses `1.png` and all six presets with a mocked provider. It reports
median local batch time over nine runs after one warm-up.

## 🖼️ 效果展示 / Demo

<div align="center">

![示例 / Demo](1.png)

</div>

## 📦 项目结构 / Project Structure

```
image-multiple-angles-3d-camera/
├── 📄 app.py              # 兼容入口 / zh, en, ja
├── 📄 app_zh.py           # 中文版入口 / Chinese UI entry
├── 📄 app_en.py           # 英文版入口 / English UI entry
├── 📄 app_ja.py           # 日文界面 / Japanese UI
├── 📄 workflow_ui.py      # 批量、历史与机位 / Batch, history and camera controls
├── 📄 session_results.py  # 会话结果和 ZIP 导出 / Session results and ZIP export
├── 🧠 core.py             # 共享核心（3D 控件 / API / 工具 / CSS / JS）
├── 📐 camera_geometry.py  # 前后端共用相机参数与吸附规则 / Shared camera geometry
├── 📄 generation_recipes.py # 生成参数 JSON 导出、校验与回填 / Settings round-trip
├── 🧪 tests/              # 种子、参数与多语言界面回归 / Regression tests
├── 📋 requirements.txt    # 依赖列表 / Dependencies
├── 📖 README.md           # 本文档 / This file
├── 🖼️ 1.png               # 示例图 / Demo image
├── 🖼️ 2.png               # 封面图 / Cover image
├── ⚡ run_zh.bat          # Windows 中文快捷启动
└── ⚡ run_en.bat          # Windows 英文快捷启动
```

## 🗂️ 架构说明 / Architecture

各语言共用 3D 控件、API、批量生成和历史记录逻辑。

```
        ┌─────────────┐
        │   app.py    │  ← 命令行入口 / CLI entry
        └──────┬──────┘
               │ 选择语言 / pick language
       ┌───────┴───────┐
       ▼               ▼
 ┌──────────┐    ┌──────────┐
 │ app_zh.py│    │ app_en.py│ ← app_ja.py
 └─────┬────┘    └─────┬────┘
       └────────┬───────┘
                ▼
          ┌──────────┐
          │ core.py  │       ← 共享核心 / shared core
          │  3D 控件  │
          │  API 调用 │
          │  工具函数 │
          │  CSS / JS │
          └──────────┘
```

> 新增语言可参考 `app_ja.py`，翻译文案字典并在 `app.py` 注册语言代码。
> To add a language, follow `app_ja.py`, translate its dictionary and register the language code in `app.py`.

## ❓ FAQ

<details>
<summary><b>报错 <code>API_ERROR:InvalidApiKey</code> / API key invalid?</b></summary>

检查启动应用时设置的环境变量 `DASHSCOPE_API_KEY` 是否正确。
Check the environment variable `DASHSCOPE_API_KEY`.
</details>

<details>
<summary><b>3D 控件不显示 / 3D widget blank?</b></summary>

需联网加载 Three.js CDN，请检查网络。如需离线，可把 `THREE_JS_HEAD` 中的 CDN 换成本地文件。
Three.js is loaded via CDN; check your network. For offline use, replace the CDN URL with a local file.
</details>

<details>
<summary><b>生成结果视角不准 / Generated view is inaccurate?</b></summary>

方位角和仰角的 LoRA 仅覆盖 8×4 离散档位，3D 拖拽松手后会自动吸附到最近档位。距离已改为连续滑块，可自由微调。
Azimuth & elevation LoRA covers 8×4 discrete steps; free dragging snaps to the nearest step on release. Distance is now a continuous slider.
</details>

<details>
<summary><b>如何让生成结果更稳定 / How to make results more stable?</b></summary>

关闭"随机化种子"，固定一个表现好的种子。
Turn off "Randomize Seed" and pin a good seed.
</details>

<details>
<summary><b>支持正上方/正下方视角 / Top / bottom view supported?</b></summary>

不支持。仰角仅覆盖 -30° ~ 60°，与 LoRA 训练范围一致。
No. Elevation is limited to -30° ~ 60°, matching the LoRA training range.
</details>

## 🤝 贡献 / Contributing

如何报告问题、在本地运行测试和提交 PR，请参阅[贡献指南](CONTRIBUTING.md)。

See the [contributing guide](CONTRIBUTING.md) to report a bug, run tests locally or open a pull request.

欢迎 Issue 和 PR！特别是 / Issues and PRs welcome! Especially:

- 🌐 新语言界面 / New language UI
- 🎮 3D 控件交互优化 / 3D widget UX improvements
- 💻 本地部署模式集成 / Local deployment integration
- 🖼️ 更多示例图 / More example images

## 🔗 相关链接 / Related Links

- [阿里云百炼平台 / Alibaba Cloud Bailian](https://bailian.console.aliyun.com/)
- [Qwen-Image-Edit API 文档 / API Docs](https://help.aliyun.com/zh/model-studio/qwen-image-edit)
- [Gradio 官方文档 / Gradio Docs](https://www.gradio.app/docs/)
- [Three.js 官网 / Three.js](https://threejs.org/)

## 💰 费用说明 / Pricing

API 模式按调用次数计费，新用户有免费额度。详见
[阿里云百炼计费说明](https://help.aliyun.com/zh/model-studio/billing)。

API mode is billed per call; new users get free quota. See
[Alibaba Cloud Bailian Pricing](https://help.aliyun.com/zh/model-studio/billing).

## 📄 License

本项目采用 [MIT 许可证](LICENSE)。分发软件副本或其实质性部分时，请保留版权声明和许可声明。

This project uses the [MIT License](LICENSE). Include the copyright and permission notices in all copies or substantial portions of the software.

**作者 / Author:** AI指挥官Felix（全网同名）

⭐ 如果这个项目对你有帮助，欢迎 Star ｜ If this project helps you, please consider giving it a star

