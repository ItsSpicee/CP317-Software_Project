"""Verify backend modules remain usable without the Reflex/UI layer."""

import subprocess
import sys
import unittest
from pathlib import Path


class BackendIndependenceTests(unittest.TestCase):
    def test_backend_imports_without_reflex_or_ui_packages(self):
        script = """
import importlib
import importlib.abc
import pkgutil
import sys

class RejectUI(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        roots = ('reflex', 'nutrispoke.pages', 'nutrispoke.states', 'nutrispoke.components')
        if any(fullname == root or fullname.startswith(root + '.') for root in roots):
            raise ImportError('Backend imported UI dependency: ' + fullname)

sys.meta_path.insert(0, RejectUI())
import nutrispoke.backend
for module in pkgutil.walk_packages(nutrispoke.backend.__path__, 'nutrispoke.backend.'):
    importlib.import_module(module.name)
"""
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parents[2],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
