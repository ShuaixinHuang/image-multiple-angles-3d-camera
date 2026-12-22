# 贡献指南 / Contributing

欢迎提交问题、改进文档、补充测试或修改代码。可以用中文或英文交流。

Issues, documentation fixes, tests and code changes are welcome. Feel free to write in Chinese or English.

## 报告问题 / Report a bug

先搜索[现有问题](https://github.com/ShuaixinHuang/image-multiple-angles-3d-camera/issues)。如果没有相同报告，请说明操作系统、Python 和 Gradio 版本、复现步骤、预期结果和实际结果。遇到 3D 预览问题时，请补充浏览器版本、相机参数和操作方式。批量生成问题请列出预设顺序和出错的视角。

Search [existing issues](https://github.com/ShuaixinHuang/image-multiple-angles-3d-camera/issues) first. For a new report, include your OS, Python and Gradio versions, steps to reproduce, and expected and actual results. For a 3D preview bug, add the browser version, camera settings and how you changed them. For a batch failure, list the presets in order and identify the view that failed.

**请保护隐私 / Protect private data**

分享日志、截图或示例前，移除 API 密钥、临时图片链接和私人图片。能用仓库中的 [1.png](1.png) 复现时，可直接引用它。

Remove API keys, temporary image URLs and private photos from logs, screenshots and examples. If the bundled [1.png](1.png) reproduces the issue, reference it directly.

## 开发环境 / Set up locally

Fork [原仓库](https://github.com/ShuaixinHuang/image-multiple-angles-3d-camera)，克隆自己的 Fork，在仓库根目录从最新的 `main` 创建分支。[持续集成](.github/workflows/tests.yml) 在 Windows 和 Ubuntu 上使用 Python 3.11、3.13 和 Node.js 24。

Fork the [upstream repository](https://github.com/ShuaixinHuang/image-multiple-angles-3d-camera), clone your fork and start a branch from an up-to-date `main`. Run the commands below from the repository root. [CI](.github/workflows/tests.yml) uses Python 3.11 and 3.13 with Node.js 24 on Windows and Ubuntu.

```sh
git switch -c fix/camera-preview
python -m venv .venv
```

按终端选择一条命令激活环境。 / Activate the environment for your shell.

| 终端 / Shell | 命令 / Command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Windows cmd | `.venv\Scripts\activate.bat` |
| bash / zsh | `source .venv/bin/activate` |

使用 UTF-8 读取依赖文件中的中文注释，避免部分 Windows 环境报解码错误。

Use UTF-8 to read the Chinese comments in the requirements file on systems with a different default encoding.

```sh
python -X utf8 -m pip install -r requirements.txt
```

## 本地检查 / Check your changes

测试和批量基准使用模拟的 DashScope 响应，无需 GPU、模型权重或 API 密钥。没有 Node.js 时，部分 JavaScript 测试会跳过。要同时运行仰角拖拽测试，请先安装与 3D 控件相同版本的 Three.js。

The tests and batch benchmark mock DashScope. They need no GPU, model weights or API key. Without Node.js, some JavaScript tests skip. To include the elevation drag test, install the same Three.js version as the camera widget before running the suite.

```sh
npm install --no-save --no-package-lock --ignore-scripts three@0.128.0
```

运行与 CI 相同的检查，并查看测试结果中是否有跳过项。 / Run the same checks as CI and look for skipped tests.

```sh
python -m unittest discover -s tests -v
python -m compileall -q core.py camera_geometry.py generation_recipes.py app.py app_zh.py app_en.py
```

| 改动 / Change | 建议验证 / Suggested check |
| --- | --- |
| 相机几何 / Camera geometry | 检查预览和提示词的方位角吸附是否一致，例如 350° 应回到 0°。 / Check that preview and prompt both snap 350° to the 0° front view. |
| 批量生成 / Batch generation | 运行 `python benchmark_batch.py`，确认六个预设只编码一次输入图。 / Check that `python benchmark_batch.py` reports one input encode for six mocked requests. |
| 界面 / UI | 分别运行 `python app.py` 和 `python app.py en`，检查中英文界面。 / Run `python app.py` and `python app.py en` separately to check both languages. |

默认界面中的生成操作会将图片发送到 DashScope，可能产生费用。仅检查预览时无需点击生成。

Generating from the default UI sends images to DashScope and may incur charges. You can check the preview without clicking Generate.

## 提交修改 / Open a pull request

1. 每个 PR 聚焦一项改动。修复缺陷时，尽量加入能在修复前复现问题的测试。<br>
   Keep the PR focused. For a bug fix, add a regression test that reproduces the original failure where practical.
2. 用 `git diff --cached` 检查待提交内容。不要提交 `.env`、`node_modules/`、模型权重或生成结果。<br>
   Review staged changes with `git diff --cached`. Leave out `.env`, `node_modules/`, model weights and generated outputs.
3. 将分支推送到自己的 Fork，向原仓库的 `main` [发起 PR](https://github.com/ShuaixinHuang/image-multiple-angles-3d-camera/compare)。说明改动原因、验证方法和未测试的部分。如有关联 Issue，请附链接。<br>
   Push your branch to your fork and [open a PR](https://github.com/ShuaixinHuang/image-multiple-angles-3d-camera/compare) against upstream `main`. Explain why the change is needed, how you tested it and what remains untested. Link related issues when available.

本项目采用 [MIT 许可证](LICENSE)。引入第三方代码或素材时，请注明来源和许可，并确认有权分享。

This project uses the [MIT License](LICENSE). For third-party code or assets, cite the source and license and check that you have permission to share them.
