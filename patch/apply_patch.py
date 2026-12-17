#!/usr/bin/env python3
"""Apply the web-search patches to upstream SiriLLM.request.js.

Usage:
    python3 patch/apply_patch.py SiriLLM.request.js            # patch in place
    python3 patch/apply_patch.py upstream.js -o patched.js     # write elsewhere

Patches (both idempotent, anchors matched by code shape, not by minified names):
  anthropic-web-search  relay + Anthropic format: append the server-side
                        web_search_20250305 tool next to generate_image.
  skip-search-preamble  keep only text after the last web_search_tool_result
                        block so Siri does not read out "let me look it up".

If any anchor is missing or ambiguous the script exits 1 and writes nothing.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Callable, Dict, List, Tuple

SEARCH_TOOL = b'{type:"web_search_20250305",name:"web_search",max_uses:3}'

# Anthropic branch of the request builder:
#   C.tools=T.map(L=>({name:L.name,description:L.description,input_schema:L.parameters}))),
#   I(H(E.baseURL,"/messages"),C)}
# Identifiers are matched generically so a re-minified upstream build still fits.
TOOLS_RE = re.compile(
    rb'(\w+)\.tools=(\w+)\.map\((\w+)=>\(\{name:\3\.name,description:\3\.description,'
    rb'input_schema:\3\.parameters\}\)\)\)(,(\w+)\((\w+)\((\w+)\.baseURL,"/messages"\),\1\)\})'
)

# Response parser for Anthropic-style content arrays.
PARSE_RE = re.compile(
    rb'if\(Array\.isArray\((\w+)\.content\)\)return\{text:\1\.content\.filter\((\w+)=>\2\.type==="text"\)'
    rb'\.map\(\2=>\2\.text\)\.join\(""\),'
)
PREAMBLE_MARK = b'lastIndexOf("web_search_tool_result")'


def _single_match(rx: "re.Pattern[bytes]", data: bytes, patch_name: str) -> "re.Match[bytes]":
    matches = list(rx.finditer(data))
    if len(matches) != 1:
        raise ValueError(f"local patch {patch_name}: anchor found {len(matches)} times")
    return matches[0]


def _patch_anthropic_web_search(data: bytes) -> bytes:
    """Relay + Anthropic format: append the server-side web_search tool.

    Appended inside the script (not via a Body override) because the provider
    body is merged last and would replace ``tools`` wholesale, dropping
    generate_image.
    """
    if SEARCH_TOOL in data:
        return data
    m = _single_match(TOOLS_RE, data, "anthropic-web-search")
    tools, cfg = m.group(1), m.group(7)
    insert = (b"," + cfg + b'.provider==="relay"&&(' + tools + b".tools=[...(" + tools
              + b".tools??[])," + SEARCH_TOOL + b"])")
    pos = m.start(4)
    return data[:pos] + insert + data[pos:]


def _patch_skip_search_preamble(data: bytes) -> bytes:
    """Only keep text after the last web_search_tool_result block.

    Models emit a short "let me look that up" sentence before searching;
    without this Siri reads it out. Falls back to all text if nothing follows.
    """
    if PREAMBLE_MARK in data:
        return data
    m = _single_match(PARSE_RE, data, "skip-search-preamble")
    e, r = m.group(1), m.group(2)
    if e in (b"q", b"j", b"w", b"a"):
        raise ValueError("local patch skip-search-preamble: identifier clash")
    repl = (b"if(Array.isArray(" + e + b".content))return{text:(()=>{let q=" + e + b".content.map(" + r
            + b"=>" + r + b".type)." + PREAMBLE_MARK + b",j=a=>a.filter(" + r + b"=>" + r
            + b'.type==="text").map(' + r + b"=>" + r + b'.text).join(""),w=j(' + e
            + b".content.slice(q+1));return w.trim()?w:j(" + e + b".content)})(),")
    return data[:m.start()] + repl + data[m.end():]


LOCAL_PATCHES: Dict[str, List[Tuple[str, Callable[[bytes], bytes]]]] = {
    "SiriLLM.request.js": [
        ("anthropic-web-search", _patch_anthropic_web_search),
        ("skip-search-preamble", _patch_skip_search_preamble),
    ],
}


def apply_local_patches(name: str, data: bytes) -> Tuple[bytes, List[str]]:
    applied: List[str] = []
    for patch_name, fn in LOCAL_PATCHES.get(name, []):
        data = fn(data)
        applied.append(patch_name)
    return data, applied


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("input", type=Path)
    ap.add_argument("-o", "--output", type=Path)
    args = ap.parse_args()
    data = args.input.read_bytes()
    try:
        out, applied = apply_local_patches("SiriLLM.request.js", data)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    target = args.output or args.input
    if out == data and target == args.input:
        print("already patched, nothing to do")
        return 0
    target.write_bytes(out)
    print(f"patched {target} ({', '.join(applied)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
