import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys

class RendererTest(unittest.TestCase):
    def test_legacy_delegation(self):
        tree=ast.parse(Path("app.py").read_text())
        route=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="exhibition_detail")
        route.decorator_list=[]
        rows=[{"museum":"m","title_zh":"A"},{"museum":"other"},{"museum":"m","title_zh":"B"}]
        master={"museums":[]}
        calls=[]
        def render(*args):
            calls.append(args)
            return "rendered"
        ns={"request":SimpleNamespace(args={"lang":"ja"}),"_load_master":lambda:master,"_render_exhibition_detail":render}
        with patch.dict(sys.modules,{"scraper":SimpleNamespace(fetch_all_exhibitions=lambda:rows)}):
            exec(compile(ast.Module(body=[route],type_ignores=[]),"app.py","exec"),ns)
            self.assertEqual(ns["exhibition_detail"]("m",1),"rendered")
            self.assertEqual(calls,[(rows[2],"m",1,[rows[0],rows[2]],master,"ja")])
            self.assertEqual(ns["exhibition_detail"]("m",2)[1],404)
            self.assertEqual(len(calls),1)
