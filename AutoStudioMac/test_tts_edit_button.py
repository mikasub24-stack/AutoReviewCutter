"""The purple SRT button requests the existing non-destructive Edit alignment."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


class TtsEditButton(unittest.TestCase):
    def setUp(self):
        self.source = Path(__file__).with_name("app.py").read_text(encoding="utf-8")
        self.module = ast.parse(self.source)
        self.app = next(n for n in self.module.body if isinstance(n, ast.ClassDef) and n.name == "App")

    def test_purple_button_passes_alignment_without_changing_capcut_mode(self):
        n = next(n for n in self.app.body if isinstance(n, ast.FunctionDef) and n.name == "start_srt_local")
        namespace = {}
        exec(compile(ast.Module(body=[n], type_ignores=[]), "app.py", "exec"), namespace)
        app = SimpleNamespace(start_srt=Mock(), v_mode=Mock())
        namespace[n.name](app)
        app.start_srt.assert_called_once_with(force_mode="edit_align")
        app.v_mode.set.assert_not_called()
        self.assertIn('"🎙  Tạo giọng → Tự căn → Edit", self.start_srt_local, kind="violet"', self.source)

    def test_blue_button_retains_only_legacy_modes(self):
        n = next(n for n in self.module.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "MODES" for t in n.targets))
        self.assertEqual([key for key, _ in ast.literal_eval(n.value)],
                         ["insert", "new", "none"])
        self.assertIn('self.start_srt, kind="primary"', self.source)


if __name__ == "__main__":
    unittest.main()
