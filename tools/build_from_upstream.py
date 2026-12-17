#!/usr/bin/env python3
"""Rebuild this repo's dist/ and module from the upstream siri-llm release.

Usage: python3 tools/build_from_upstream.py [--ref master]

Downloads the upstream Surge module, the five dist scripts and the license
files, applies patch/apply_patch.py to SiriLLM.request.js and rewrites the
module so every script-path points at this repository. Nothing is written
if a patch anchor is missing.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "https://raw.githubusercontent.com/githubdulong/Script/{ref}/BabyBackup/siri-llm"
UPSTREAM_DIST = "https://raw.githubusercontent.com/githubdulong/Script/master/BabyBackup/siri-llm/dist"
SELF_DIST = "https://raw.githubusercontent.com/iliuyi/siri-llm-websearch/main/dist"
SCRIPTS = ["SiriLLM.request.js", "SiriLLM.account.js", "SiriLLM.image.js", "SiriLLM.web.js", "SiriLLM.panel.js"]
LICENSE_FILES = ["LICENSE", "NOTICE", "licenses/NSNanoCat-util.txt"]


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "siri-llm-websearch-build"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def load_patcher():
    spec = importlib.util.spec_from_file_location("apply_patch", ROOT / "patch" / "apply_patch.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rewrite_module(text: str) -> str:
    if UPSTREAM_DIST not in text:
        raise ValueError("upstream script-path base not found in module")
    text = text.replace(UPSTREAM_DIST, SELF_DIST)
    text = re.sub(r"^#!name = .*$", "#!name = Siri 大模型（联网搜索版）", text, count=1, flags=re.M)
    text = re.sub(r"^#!author = .*$", "#!author = baby (Yu9191), web search patch by iliuyi", text, count=1, flags=re.M)
    if "#!homepage" not in text:
        text = re.sub(r"^(#!category = .*)$", r"\1\n#!homepage = https://github.com/iliuyi/siri-llm-websearch",
                      text, count=1, flags=re.M)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if line.startswith("#!arguments ="):
            line = re.sub(r'Provider:"[^"]*"', 'Provider:"relay"', line, count=1)
            line = re.sub(r'RelayFormat:"[^"]*"', 'RelayFormat:"anthropic"', line, count=1)
            lines[i] = line
        elif line.startswith("#!arguments-desc ="):
            lines[i] = line.replace("不确定就保持 openai。", "联网搜索只在 anthropic 格式下生效（本仓库补丁）。")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="master")
    args = ap.parse_args()
    base = UPSTREAM.format(ref=args.ref)
    patcher = load_patcher()

    out: dict = {}
    module = fetch(f"{base}/Siri.LLM.sgmodule").decode("utf-8")
    version = re.search(r"^#!version = (.+)$", module, re.M)
    out["Siri.LLM.sgmodule"] = rewrite_module(module).encode("utf-8")
    for name in SCRIPTS:
        data = fetch(f"{base}/dist/{name}")
        if name == "SiriLLM.request.js":
            data, applied = patcher.apply_local_patches(name, data)
            print("patched", name, applied)
        out[f"dist/{name}"] = data
    for name in LICENSE_FILES:
        out[f"upstream/{name}"] = fetch(f"{base}/{name}")

    for rel, data in out.items():
        p = ROOT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        print("wrote", rel, len(data))
    print("upstream version", version.group(1) if version else "?")
    return 0


if __name__ == "__main__":
    sys.exit(main())
