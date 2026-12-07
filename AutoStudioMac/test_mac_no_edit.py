# -*- coding: utf-8 -*-
"""Ban Mac KHONG co phan Edit: khong co tab Edit, khong co che do / nut «→ Edit» o Long tieng, khong co «Mo trong Edit» o SmartCut.
Windows giu nguyen. (osx.EDIT_ON = tat tren Mac, hoac dat AUTOSTUDIO_NO_EDIT=1 de thu.)"""
import os, re, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf8").read()


def child(code, **env):
    e = dict(os.environ, AUTOSTUDIO_FAKE_TK="1")
    e.pop("AUTOSTUDIO_NO_EDIT", None)
    e.update(env)
    r = subprocess.run([sys.executable, "-W", "ignore", "-c", "import sys; sys.path.insert(0, %r)\n%s" % (HERE, code)], cwd=HERE, env=e, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout.strip(), r.stderr[-1500:]


class Flag(unittest.TestCase):
    def test_flag_follows_platform(self):
        rc, out, err = child("import osx; print(osx.IS_MAC, osx.EDIT_ON)")
        self.assertEqual((rc, out), (0, "%s %s" % (sys.platform == "darwin", sys.platform != "darwin")), err)
        rc, out, err = child("import sys; sys.platform = 'darwin'\nimport osx; print(osx.IS_MAC, osx.EDIT_ON)")
        self.assertEqual((rc, out), (0, "True False"), err)
        rc, out, err = child("import osx; print(osx.EDIT_ON)", AUTOSTUDIO_NO_EDIT="1")
        self.assertEqual((rc, out), (0, "False"), err)

    def test_tabs_without_edit(self):
        rc, out, err = child("import fake_tk, tabs; print('edit' in tabs.KEYS, len(tabs.TOOLS), tabs.get('edit') is None)", AUTOSTUDIO_NO_EDIT="1")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.split()[0], "False", out)
        self.assertEqual(out.split()[2], "True", out)

    def test_tabs_default_follows_platform(self):
        # Windows / Linux: co tab Edit ngay sau SmartCut. Mac: khong co.
        rc, out, err = child("import fake_tk, tabs; k = tabs.KEYS; print('edit' in k, k.index('edit') == k.index('smartcut') + 1 if 'edit' in k else None)")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "False None" if sys.platform == "darwin" else "True True")

    def test_other_tabs_untouched(self):
        a = child("import fake_tk, tabs; print(','.join(tabs.KEYS))")[1].split(",")
        b = child("import fake_tk, tabs; print(','.join(tabs.KEYS))", AUTOSTUDIO_NO_EDIT="1")[1].split(",")
        self.assertEqual([k for k in a if k != "edit"], b)
        for k in ("tts", "asr", "asrbili", "ninhdon", "smartcut", "ytdl", "license"):
            self.assertIn(k, b)


class Wiring(unittest.TestCase):
    def test_tts_edit_modes_and_buttons_gated(self):
        app = rd("app.py")
        self.assertIn('if not osx.EDIT_ON:', app)
        self.assertRegex(app, r'MODES = \[m for m in MODES if m\[0\] not in \("edit", "edit_align"\)\]')
        for call in ('editgo.pack(side="left", padx=5)', 'self.go_local.pack(side="left", padx=8)'):
            i = app.index(call)
            self.assertEqual(app[:i].rstrip().splitlines()[-1].strip(), "if osx.EDIT_ON:", call)
        i = app.index('label(r, "Video gốc", MUTED)')
        self.assertIn("if osx.EDIT_ON:", app[i - 400:i])
        self.assertIn('("edit" in root.nav) == osx.EDIT_ON', app)

    def test_saved_edit_mode_falls_back_to_insert(self):
        self.assertIn('self.cfg["mode"] if self.cfg["mode"] in [m for m, _ in MODES] else "insert"', rd("app.py"))

    def test_smartcut_edit_buttons_gated(self):
        for f, btn in (("storyui.py", "self.b7.pack"), ("evenui.py", "self.b_ed.pack")):
            s = rd("smartcut", f)
            i = s.index(btn)
            self.assertEqual(s[:i].rstrip().splitlines()[-1].strip().split("#")[0].strip(), "if osx.EDIT_ON:", f)
            self.assertIn("import osx", s)

    def test_mac_hints_do_not_mention_edit(self):
        app = rd("app.py")
        self.assertIn('"Các bộ lọc và hiệu ứng CapCut chỉ áp khi mở project CapCut. Chọn «Không» để giữ nguyên."', app)
        self.assertIn('if osx.EDIT_ON else\n                  "«Đổi cao độ» bật thì', app)

    def test_mac_workflow_no_longer_builds_edit(self):
        wf = rd("..", ".github", "workflows", "autostudio-mac.yml")
        self.assertNotIn("Edit render tests", wf)
        self.assertNotIn("test_edit_integration", wf)
        sh = rd("build_mac.sh")
        self.assertNotIn("edit_stickers.py", sh)
        self.assertNotIn("edit_assets", sh)


if __name__ == "__main__":
    unittest.main()
