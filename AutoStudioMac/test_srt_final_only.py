import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from subvoice import drafts, srtio, store, translate


class ArchiveOcrDrafts(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        p=patch.object(store,"DATA",str(self.root/"app-data"))
        p.start()
        self.addCleanup(p.stop)
        self.pic=self.root/"video"
        self.pic.mkdir()
        self.src=self.pic/"9h (đã bù).srt"
        row=dict(start=0.,end=1.5,text="你好")
        srtio.write_srt([row],str(self.src))
        self.entries=srtio.load_srt(self.src)
        self.raw=self.pic/"9h.srt"
        self.raw.write_bytes(self.src.read_bytes())
        self.report=self.pic/"9h - câu bù.txt"
        self.report.write_text("report",encoding="utf-8")
        self.check=self.pic/"9h.kiểm tra sub.txt"
        self.check.write_text("gaps",encoding="utf-8")

    def cache(self,text="Xin chào"):
        return SimpleNamespace(text=lambda n:text,blank=lambda n:False,is_done=lambda n:bool(text),edited=set())

    def test_managed_after_success_public_folder_has_one_final_and_drafts_remain_recoverable(self):
        drafts.register(self.src,[self.raw,self.report,self.check])
        original=self.src.read_bytes()
        out, miss=translate.save_output(self.entries,self.cache(),str(self.src),"gemini")
        self.assertEqual(miss,0)
        self.assertEqual(Path(out).name,"9h dịch xong.srt")
        self.assertEqual(sorted(x.name for x in self.pic.iterdir() if x.is_file()),sorted([Path(out).name,self.raw.name]))
        archived=Path(drafts.available_source(self.src))
        self.assertEqual(archived.read_bytes(),original)
        self.assertEqual(self.raw.read_bytes(),original)
        self.assertEqual(srtio.load_srt(out)[0]["ts"],self.entries[0]["ts"])
        second, _=translate.save_output(self.entries,self.cache("Chào anh"),str(archived),"gpt")
        self.assertEqual(out,second)

    def test_untranslated_or_chinese_keeps_drafts(self):
        drafts.register(self.src,[self.raw,self.report,self.check])
        for incomplete in ("","你好"):
            out,miss=translate.save_output(self.entries,self.cache(incomplete),str(self.src),"gemini")
            self.assertGreater(miss,0)
            self.assertIn("dịch dở",out)
            self.assertTrue(all(p.exists() for p in (self.raw,self.src,self.check,self.report)))

    def test_changing_provider_after_partial_leaves_one_final(self):
        drafts.register(self.src,[self.raw,self.report,self.check])
        partial,miss=translate.save_output(self.entries,self.cache(""),str(self.src),"gemini")
        self.assertTrue(miss and Path(partial).exists())
        done,miss=translate.save_output(self.entries,self.cache(),str(self.src),"gpt")
        self.assertEqual(miss,0)
        self.assertEqual(sorted(p.name for p in self.pic.iterdir() if p.is_file()),sorted([Path(done).name,self.raw.name]))

    def test_real_workspace_never_lists_working_srt_and_one_draft_across_providers(self):
        source, report=drafts.create_workspace(self.src,self.report)
        dst=Path(source)
        dst.write_bytes(self.src.read_bytes())
        self.src.unlink()  # fixture: only simulate the newly generated workspace copy
        Path(report).write_text("báo cáo",encoding="utf-8")
        self.report.unlink()
        self.check.unlink()
        drafts.register(source,input_source=self.raw)
        raw_bytes=self.raw.read_bytes()
        raw_mtime=self.raw.stat().st_mtime_ns
        self.assertEqual(drafts.working_for_raw(self.raw),source)
        first,miss=translate.save_output(self.entries,self.cache(""),source,"gemini")
        second,miss=translate.save_output(self.entries,self.cache("你好"),source,"gpt")
        self.assertEqual(first,second)
        self.assertEqual(Path(first).name,"9h dịch dở.srt")
        self.assertEqual(miss,1)
        self.assertEqual(sorted(p.name for p in self.pic.iterdir() if p.is_file()),sorted([self.raw.name,Path(first).name]))
        final,miss=translate.save_output(self.entries,self.cache(),source,"gpt")
        self.assertEqual(miss,0)
        self.assertEqual(Path(final).name,"9h dịch xong.srt")
        self.assertEqual(sorted(p.name for p in self.pic.iterdir() if p.is_file()),sorted([self.raw.name,Path(final).name]))
        self.assertEqual(self.raw.read_bytes(),raw_bytes)
        self.assertEqual(self.raw.stat().st_mtime_ns,raw_mtime)
        self.assertTrue(dst.exists())
        self.raw.write_bytes(b"user-replaced")
        self.assertIsNone(drafts.working_for_raw(self.raw))

    def test_standalone_ocr_does_not_move_the_input_srt_or_any_untracked_file(self):
        drafts.register(self.src,[self.report])
        translate.save_output(self.entries,self.cache(),str(self.src),"gemini")
        self.assertTrue(self.raw.exists())
        self.assertTrue(self.check.exists())
        self.assertFalse(self.report.exists())

    def test_untracked_and_modified_files_not_archived(self):
        out,_=translate.save_output(self.entries,self.cache(),str(self.src),"gemini")
        self.assertTrue(self.src.exists())
        self.assertIn("gemini",out)
        drafts.register(self.src,[self.raw,self.report])
        self.raw.write_text("file changed by user",encoding="utf-8")
        translate.save_output(self.entries,self.cache(),str(self.src),"gemini")
        self.assertEqual(self.raw.read_text(encoding="utf-8"),"file changed by user")

    def test_manually_named_final_is_not_overwritten(self):
        drafts.register(self.src,[self.raw])
        other=self.pic/"9h dịch xong.srt"
        other.write_text("my file",encoding="utf-8")
        out,_=translate.save_output(self.entries,self.cache(),str(self.src),"gemini")
        self.assertNotEqual(Path(out),other)
        self.assertEqual(other.read_text(encoding="utf-8"),"my file")
