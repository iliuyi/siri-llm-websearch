"""Offline tests for patch/apply_patch.py.  Run: python3 -m unittest discover tests"""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("apply_patch", ROOT / "patch" / "apply_patch.py")
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)

# Shapes copied from upstream SiriLLM.request.js 1.6.2 (minified).
TOOLS_SNIP = (
    rb'if(e.format==="anthropic"){let c={model:e.model};return r?.length&&(c.tools=r.map(l=>({name:l.name,'
    rb'description:l.description,input_schema:l.parameters}))),i(H(e.baseURL,"/messages"),c)}'
)
PARSE_SNIP = (
    rb'function dt(e){if(Array.isArray(e.content))return{text:e.content.filter(r=>r.type==="text")'
    rb'.map(r=>r.text).join(""),toolCalls:[]};}'
)
SEARCH_TOOL = b'{type:"web_search_20250305",name:"web_search",max_uses:3}'
PREAMBLE_MARK = b'lastIndexOf("web_search_tool_result")'


def request_js(tools=TOOLS_SNIP, parse=PARSE_SNIP):
    return b"!function(){" + tools + b";" + parse + b"}();"


class ApplyPatchTest(unittest.TestCase):
    def test_both_patches_applied(self):
        out, applied = ap.apply_local_patches("SiriLLM.request.js", request_js())
        self.assertEqual(applied, ["anthropic-web-search", "skip-search-preamble"])
        self.assertEqual(out.count(SEARCH_TOOL), 1)
        self.assertIn(b'e.provider==="relay"&&(c.tools=[...(c.tools??[]),' + SEARCH_TOOL + b']),i(H(', out)
        self.assertEqual(out.count(PREAMBLE_MARK), 1)

    def test_idempotent(self):
        once, _ = ap.apply_local_patches("SiriLLM.request.js", request_js())
        twice, _ = ap.apply_local_patches("SiriLLM.request.js", once)
        self.assertEqual(once, twice)

    def test_renamed_minified_identifiers(self):
        tools = (TOOLS_SNIP.replace(b"c.tools", b"q.tools").replace(b"r.map", b"z.map")
                 .replace(b"l=>", b"k=>").replace(b"l.", b"k.").replace(b"i(H(e.", b"u(V(m.")
                 .replace(b"),c)}", b"),q)}"))
        parse = PARSE_SNIP.replace(b"e.content", b"n.content").replace(b"r=>r.", b"s=>s.")
        out, _ = ap.apply_local_patches("SiriLLM.request.js", request_js(tools, parse))
        self.assertIn(b'm.provider==="relay"&&(q.tools=[...(q.tools??[]),' + SEARCH_TOOL + b']),u(V(', out)
        self.assertIn(b"let q=n.content.map(s=>s.type)." + PREAMBLE_MARK, out)

    def test_missing_anchor_raises(self):
        with self.assertRaises(ValueError):
            ap.apply_local_patches("SiriLLM.request.js",
                                   request_js(tools=TOOLS_SNIP.replace(b'"/messages"', b'"/v2/messages"')))
        with self.assertRaises(ValueError):
            ap.apply_local_patches("SiriLLM.request.js",
                                   request_js(parse=PARSE_SNIP.replace(b'r.type==="text"', b'r.kind==="text"')))

    def test_cli_failure_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "SiriLLM.request.js"
            broken = request_js(tools=b"nothing here")
            p.write_bytes(broken)
            r = subprocess.run([sys.executable, str(ROOT / "patch" / "apply_patch.py"), str(p)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertEqual(p.read_bytes(), broken)

    def test_shipped_dist_is_patched(self):
        data = (ROOT / "dist" / "SiriLLM.request.js").read_bytes()
        self.assertEqual(data.count(SEARCH_TOOL), 1)
        self.assertEqual(data.count(PREAMBLE_MARK), 1)
        again, _ = ap.apply_local_patches("SiriLLM.request.js", data)
        self.assertEqual(again, data)


if __name__ == "__main__":
    unittest.main()
