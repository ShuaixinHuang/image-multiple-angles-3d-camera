"""Probe a running Compose service or start and check a Windows launcher."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import urlsplit
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
TITLES = {"zh": "3D 相机视角控制", "en": "3D Camera Control"}


def check_ui(lang, port, process=None):
    base = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 90
    while True:
        if process is not None and process.poll() is not None:
            raise RuntimeError(f"Launcher exited early with code {process.returncode}")
        try:
            with urlopen(base + "/config", timeout=5) as response:
                config = json.load(response)
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(1)

    if TITLES[lang] not in config["title"]:
        raise RuntimeError(f"Unexpected UI title: {config['title']}")
    dataset = next(c for c in config["components"] if c["type"] == "dataset")
    example = dataset["props"]["samples"][0][0]
    with urlopen(base + urlsplit(example["url"]).path, timeout=10) as response:
        if response.read() != (ROOT / "1.png").read_bytes():
            raise RuntimeError("Bundled example image differs from the original")
    print(f"{lang} UI and example image OK on port {port}")


def check_windows(lang, port):
    env = dict(os.environ, GRADIO_SERVER_PORT=str(port), GRADIO_NUM_PORTS="1",
               DASHSCOPE_API_KEY="", UV_OFFLINE="1")
    process = subprocess.Popen(
        ["cmd.exe", "/d", "/c", f"run_{lang}.bat", "--no-browser"], cwd=ROOT, env=env
    )
    try:
        check_ui(lang, port, process)
    finally:
        if process.poll() is None:
            subprocess.run(["taskkill.exe", "/pid", str(process.pid), "/t", "/f"], check=True)
        process.wait(timeout=10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lang", choices=TITLES)
    parser.add_argument("port", type=int)
    parser.add_argument("--windows", action="store_true", help="run after --install-only")
    args = parser.parse_args()
    if args.windows:
        check_windows(args.lang, args.port)
    else:
        check_ui(args.lang, args.port)
