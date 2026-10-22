"""Fetch verified Ubuntu ARM64 build inputs on the connected build computer."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "build/jetson-offline/downloads"


def download(item):
    target = CACHE / item["filename"]
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == item["sha256"]:
        return str(target)
    partial = target.with_suffix(target.suffix + ".part")
    urls = item.get("mirrors", []) + [item["url"]]
    for url in urls:
        print("Downloading " + item["filename"], flush=True)
        result = subprocess.run([shutil.which("curl.exe") or "curl", "--fail", "--location", "--silent",
                                 "--show-error", "--connect-timeout", "10", "--max-time", "180",
                                 "--output", str(partial), url])
        if result.returncode == 0 and hashlib.sha256(partial.read_bytes()).hexdigest() == item["sha256"]:
            partial.replace(target)
            return str(target)
    raise RuntimeError("Unable to download verified input: " + item["filename"])


def wheel(project, version, platform="any"):
    url = "https://pypi.org/pypi/{}/{}/json".format(project, version)
    with urllib.request.urlopen(url, timeout=20) as response:
        metadata = json.load(response)
    files = [item for item in metadata["urls"] if item["filename"].endswith(".whl")
             and ("manylinux2014_aarch64" in item["filename"] if platform == "arm64"
                  else item["filename"].endswith("any.whl"))]
    if len(files) != 1:
        raise RuntimeError("Unexpected wheel selection: " + project)
    item = files[0]
    return {"filename": item["filename"], "url": item["url"], "sha256": item["digests"]["sha256"],
            "mirrors": [item["url"].replace("https://files.pythonhosted.org/", "https://mirrors.aliyun.com/pypi/")]}


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    inputs = [
        {"filename": "ubuntu-base-18.04.5-base-arm64.tar.gz",
         "url": "https://cdimage.ubuntu.com/ubuntu-base/releases/18.04/release/ubuntu-base-18.04.5-base-arm64.tar.gz",
         "sha256": "9327cf905e818c38ba04605e40fbe11ac6548537786dc12936ca5819f8a563ad",
         "mirrors": ["https://mirrors.ustc.edu.cn/ubuntu-cdimage/ubuntu-base/releases/18.04/release/ubuntu-base-18.04.5-base-arm64.tar.gz"]},
        {"filename": "qemu-user_10.2.1+ds-1ubuntu3_amd64.deb",
         "url": "https://archive.ubuntu.com/ubuntu/pool/universe/q/qemu/qemu-user_10.2.1+ds-1ubuntu3_amd64.deb",
         "sha256": "e6bdaac070232a44b8657cad84ac0853d84b7167b55af82370af040291f55bd8",
         "mirrors": ["https://mirrors.aliyun.com/ubuntu/pool/universe/q/qemu/qemu-user_10.2.1+ds-1ubuntu3_amd64.deb"]},
    ]
    pinned = [("pip", "21.3.1"), ("setuptools", "59.6.0"), ("wheel", "0.37.1"),
              ("altgraph", "0.17.3"), ("importlib-metadata", "4.8.3"), ("zipp", "3.6.0"),
              ("typing-extensions", "4.1.1"), ("pyinstaller-hooks-contrib", "2021.5"),
              ("packaging", "21.3"), ("pyparsing", "3.0.9")]
    with ThreadPoolExecutor(max_workers=4) as executor:
        resources = list(executor.map(download, inputs))
        inputs.extend(executor.map(lambda value: wheel(*value), pinned))
        inputs.append(wheel("pyinstaller", "4.10", "arm64"))
        list(executor.map(download, inputs[2:]))
    pygame_lock = json.loads((ROOT / "packaging/jetson/vendor-lock.json").read_text(encoding="utf-8"))
    pygame_source = ROOT / "build/vendor" / pygame_lock["filename"]
    if not pygame_source.is_file() or hashlib.sha256(pygame_source.read_bytes()).hexdigest() != pygame_lock["sha256"]:
        raise RuntimeError("Run packaging/build_jetson.py once to cache the pinned pygame wheel")
    shutil.copy2(str(pygame_source), str(CACHE / pygame_source.name))
    inputs.append(pygame_lock)
    (CACHE / "download-lock.json").write_text(json.dumps(inputs, indent=2), encoding="utf-8")
    print("Verified build inputs ready in " + str(CACHE), flush=True)
