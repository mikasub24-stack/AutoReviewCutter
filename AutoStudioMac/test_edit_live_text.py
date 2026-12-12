"""Tab Edit, o «Nội dung» cua lop chu: go xong chu tu ap len khung xem + timeline (khong phai doi bam «Lưu»), khong de chu lop cu len lop moi."""
from copy import deepcopy
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock

from edit_tab import Page


class Box:
    def __init__(self, text):
        self.text = text

    def value(self):
        return self.text


class LiveText(TestCase):
    def page(self, text="Cơm ảnh mạng", sel=("layers", 1)):
        layers = [dict(kind="text", text="một", start=0, end=2), dict(kind="text", text=text, start=2, end=4, font="Anton"), dict(kind="blur", start=0, end=4)]
        p = NS(p=dict(clips=[], layers=layers, audio=[]), sel=sel, undo=[], dirty=False, text_box=Box(text),
               fields={"text": NS(get=lambda: text)}, draw=Mock(), draw_timeline=Mock(), after_cancel=Mock(), after=Mock(return_value="job"),
               _export_lock=Mock(return_value=False), _locked=Mock(return_value=False), live_text=Mock())
        p.current = lambda: p.p[p.sel[0]][p.sel[1]] if p.sel else None
        p.checkpoint = Mock(side_effect=lambda: p.undo.append(deepcopy(p.p)))
        p._text_for = (p.sel, id(p.current()))
        return p

    def test_typed_text_reaches_the_layer_and_redraws_only_preview_and_timeline(self):
        p = self.page()
        p.text_box.text = "Cầm ảnh mạng sang Việt Nam kiểm"
        self.assertTrue(Page.live_text(p))
        self.assertEqual(p.p["layers"][1]["text"], "Cầm ảnh mạng sang Việt Nam kiểm")
        self.assertEqual(p.p["layers"][1]["font"], "Anton")                     # cac truong khac nguyen
        p.draw.assert_called_once()
        p.draw_timeline.assert_called_once()
        self.assertTrue(p.dirty)
        self.assertEqual(p.p["layers"][0]["text"], "một")                       # lop khac khong bi dong toi

    def test_typing_is_debounced_to_one_pending_job(self):
        p = self.page()
        p._text_job = "cu"
        Page._text_changed(p)
        p.after_cancel.assert_called_once_with("cu")                            # lan go truoc bi huy
        p.after.assert_called_once()
        self.assertEqual(p.after.call_args.args[0], 450)
        self.assertEqual(p._text_job, "job")

    def test_one_undo_step_for_a_run_of_typing_but_a_new_step_after_a_long_pause_or_other_layer(self):
        p = self.page()
        for t in ("Cầ", "Cầm", "Cầm ảnh"):
            p.text_box.text = t
            Page.live_text(p)
        self.assertEqual(p.checkpoint.call_count, 1)                            # go lien tuc: mot buoc Ctrl+Z
        self.assertEqual(p.undo[0]["layers"][1]["text"], "Cơm ảnh mạng")        # va quay ve dung chu truoc khi go
        p._live_text_at -= 10.                                                  # nghi lau roi go tiep
        p.text_box.text = "Cầm ảnh mới"
        Page.live_text(p)
        self.assertEqual(p.checkpoint.call_count, 2)

    def test_nothing_changes_when_unchanged_empty_locked_exporting_or_not_a_text_layer(self):
        p = self.page()
        self.assertFalse(Page.live_text(p))                                     # chua go gi
        p.text_box.text = "   "
        self.assertFalse(Page.live_text(p))                                     # xoa het de go lai: khong ap chu rong
        p.text_box.text = "moi"
        p._locked.return_value = True
        self.assertFalse(Page.live_text(p))
        p._locked.return_value = False
        p._export_lock.return_value = True
        self.assertFalse(Page.live_text(p))
        p._export_lock.return_value = False
        p.sel = ("layers", 2)
        p._text_for = (p.sel, id(p.current()))
        self.assertFalse(Page.live_text(p))                                     # lop che mo
        self.assertEqual(p.p["layers"][1]["text"], "Cơm ảnh mạng")
        p.checkpoint.assert_not_called()
        p.draw.assert_not_called()

    def test_text_of_the_old_layer_never_lands_on_the_newly_selected_one(self):
        p = self.page()
        p.text_box.text = "chu cua lop cu"
        p.sel = ("layers", 0)                                                   # vua doi lop chon, bang thuoc tinh chua nap lai
        self.assertFalse(Page.live_text(p))
        self.assertEqual(p.p["layers"][0]["text"], "một")
        p._text_for = (p.sel, id(p.current()))                                  # bang da nap chu lop moi
        p.text_box.text = "một"
        self.assertFalse(Page.live_text(p))                                     # giong het: khong lam gi
        p.checkpoint.assert_not_called()

    def test_no_selection_is_harmless(self):
        p = self.page(sel=None)
        self.assertFalse(Page.live_text(p))
