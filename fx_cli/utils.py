from __future__ import annotations
import hashlib, subprocess, shutil, json
from pathlib import Path

def sh(cmd, cwd=None, capture=True, check=False):
    return subprocess.run(cmd, cwd=cwd, capture_output=capture, text=True, check=check)

def sha256(path: str|Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1<<20), b""):
            h.update(chunk)
    return h.hexdigest()

def ensure_dir(p: str|Path) -> None:
    Path(p).mkdir(parents=True, exist_ok=True)

def write_text(path: str|Path, content: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(content, encoding="utf-8")

def dump_json(path: str|Path, data: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
