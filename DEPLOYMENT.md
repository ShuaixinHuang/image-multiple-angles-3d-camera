# 部署指南 / Deployment guide

这两种方式都使用 API 模式，无需 GPU。未设置密钥时仍可打开界面、试用示例图片和调整相机。生成图片会将输入发送到 DashScope，并可能产生费用。

Both options run the API edition without a GPU. You can preview the example and adjust the camera without a key. Generating images sends the input to DashScope and may incur charges.

## Windows

1. 下载并解压整个项目，或用 Git 克隆。将文件放在可写的本地目录中。
2. 双击 `run_zh.bat`（中文）或 `run_en.bat`（英文）。首次启动需要联网，请保留命令窗口，等待浏览器打开。
3. 关闭服务时在命令窗口按 Ctrl+C。再次双击会复用环境并检查依赖。

Extract the entire project into a writable folder or clone it with Git. Double-click `run_zh.bat` for Chinese or `run_en.bat` for English. The first run needs internet access. Keep the console open while using the app. Press Ctrl+C to stop it. Later launches reuse the environment and check dependencies.

启动器优先复用 uv。没有 uv 时，会从 [Astral 的发布页](https://github.com/astral-sh/uv/releases/tag/0.12.19) 下载对应 Windows x64 或 ARM64 的压缩包，校验 SHA-256，再解压到 `.camera-windows`。uv 会按需获取 Python 3.11。无需管理员权限，也不会向现有 Python 环境安装依赖。

The launcher reuses uv when available. Otherwise it downloads the Windows x64 or ARM64 archive from the linked release and verifies its SHA-256 before extraction. uv obtains Python 3.11 if needed. Packages go into a dedicated virtual environment under `.camera-windows`. No administrator access is needed.

### 命令行 / PowerShell

```powershell
.\run_zh.bat --install-only
.\run_en.bat --no-browser
```

仅安装用 `--install-only`，启动但不打开浏览器用 `--no-browser`。两个启动器都支持这两个选项。若环境损坏，先停止服务，将 `.camera-windows` 改名后再启动。

Both launchers accept `--install-only` to prepare dependencies or `--no-browser` to start without opening a tab. To rebuild a broken installation, stop the app, rename `.camera-windows` and relaunch.

使用 API 时，按[密钥设置说明](README.md#-快速开始--quick-start)在 PowerShell 设置 `DASHSCOPE_API_KEY` 后，从同一窗口运行启动器。双击启动时请使用 Windows 用户环境变量。启动器不会读取 Compose 的 `.env` 文件。

For generation, set `DASHSCOPE_API_KEY` in the same PowerShell session before running the launcher, or set a Windows user environment variable before double-clicking. The launchers do not read the Compose `.env` file.

## Docker Compose

在项目根目录运行以下命令，默认使用中文界面，仅绑定本机。
Run these commands from the project root with Docker Compose v2. The default UI is Chinese and the published port is bound to localhost.

```sh
docker compose up -d --build
docker compose ps
docker compose logs -f camera
```

服务状态为 `healthy` 后访问 [http://127.0.0.1:7860](http://127.0.0.1:7860)。按 Ctrl+C 退出日志，运行 `docker compose down` 停止并移除容器。

Once the service is healthy, open [http://127.0.0.1:7860](http://127.0.0.1:7860). Ctrl+C exits the log viewer. Run `docker compose down` to stop and remove the container.

可选配置放到终端环境变量或项目根目录的 `.env` 文件中。切换到英文并修改本机端口的示例配置如下。

Set overrides in the shell or in a local `.env` next to `compose.yaml`. This example selects English and changes the host port.

```dotenv
CAMERA_LANG=en
CAMERA_PORT=7861
# DASHSCOPE_API_KEY=...
```

如需生成图片，取消最后一行注释并填入自己的密钥。保存后运行 `docker compose up -d`，访问 [http://127.0.0.1:7861](http://127.0.0.1:7861)。不要提交或分享含有密钥的文件和配置输出。

To enable generation, uncomment the last line and replace the placeholder with your own key. Reapply changes with `docker compose up -d` and visit [http://127.0.0.1:7861](http://127.0.0.1:7861). Keep files and configuration output containing keys private.
