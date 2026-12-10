"""Production stage adapters. No Tk calls or provider credentials in job files."""
from pathlib import Path
import json
import os
from uuid import uuid4

from .workflow import atomic_json
from .layout import apply_layout
from .choices import translation_cache_label


class Stages:
    def __init__(self, ffmpeg, translation, prompt, report, measure=None):
        self.ffmpeg = ffmpeg
        self.translation = translation
        self.prompt = prompt
        self.report = report
        self.measure = measure

    def adapters(self):
        return {name:getattr(self,name) for name in ("extract","fill","translate","dub","edit","render")}

    def log(self, message):
        self.report(str(message))

    def progress(self, percent, message):
        if self.measure:self.measure(percent,str(message))
        else:self.log(message)

    def extract(self, job, source, cancel):
        from subvoice import hardsub, asr_cloud
        p = job.state["preset"]
        opts = dict(p.get("extract_opts", {}),speed=p["video_rate"])
        # No session data stored in automatic jobs, no switching providers on rejection.
        method = p["method"]
        if method=="bilibili":
            from subvoice import store
            opts.update(server=method,fallback=False,cache_dir=str(Path(store.DATA)/"asr_cache"))
        if p.get("fill") and method!="ocr":
            opts.update(gap_check=True,ocr_check=False)
        fn = hardsub.extract if method == "ocr" else asr_cloud.transcribe_video
        result = fn(source,opts,log=self.log,progress=self.progress,cancel=cancel.is_set,
                    out_dir=str(job.folder))
        if not result.get("entries") or not result.get("srt"):
            raise ValueError("Không lấy được phụ đề. Kiểm tra vùng quét hoặc nguồn nhận dạng.")
        if result.get("gaps_left") and not p.get("fill"):
            raise ValueError("Có đoạn nghi sót lời. Kiểm tra SRT trước khi lồng tiếng hoặc bật bù từ hình.")
        if p.get("fill") and method!="ocr":
            atomic_json(job.folder/"ocr-suspect-gaps.json",{
                "checked":bool(result.get("speech")),"gaps":result.get("gaps_left") or [],
            })
        return result["srt"]

    def fill(self, job, srt, cancel):
        from subvoice import asr_cloud, hardfill, hardsub, srtio
        p = job.state["preset"]
        video=job.state["source"][0]
        rate=p["video_rate"]
        try:
            saved=json.loads((job.folder/"ocr-suspect-gaps.json").read_text(encoding="utf-8"))
        except (OSError,ValueError):
            saved={}
        gaps=saved.get("gaps") if saved.get("checked") is True else None
        if not isinstance(gaps,list):
            # Jobs paused on older builds have an SRT but no structured list.
            # Recheck audio only: no new upload, no full-video OCR fallback.
            self.progress(0,"Đối chiếu âm thanh với SRT đã lưu, không dò hình toàn video…")
            entries=[dict(row,start=row["start"]*rate,end=row["end"]*rate) for row in srtio.load_srt(srt)]
            speech=hardsub.speech_segments(video,cancel.is_set)
            gaps=[[a/rate,b/rate] for a,b in hardsub.find_gaps(speech,entries,min_len=.5,hole=1.)
                  if b-a>=asr_cloud.REPORT_MIN_GAP]
            atomic_json(job.folder/"ocr-suspect-gaps.json",{"checked":True,"gaps":gaps})
        if not gaps:
            self.progress(100,"Không có đoạn nghi thiếu, bỏ qua OCR bù.")
            return srt
        result = hardfill.fill_missing(video,srt,
            dict(p.get("ocr_opts", {}),suspect_gaps=gaps,subtitle_rate=rate,write=False,skip_static_ocr=True,strict_suspect_gaps=True),
            log=self.log,progress=self.progress,cancel=cancel.is_set,out_dir=str(job.folder))
        if result.get("review"):
            # Review items are differences, not approved additions. The merged
            # SRT already preserves those source cues and only adds safe fills.
            self.log("OCR bù: %s chỗ khác chữ hoặc lệch mốc. Giữ câu SRT hiện có, tiếp tục dịch." % result["review"])
        return result.get("srt") or srt

    def translate(self, job, srt, cancel):
        from subvoice import translate as tr, srtio
        import speakers
        rows = srtio.load_srt(srt)
        if not rows:
            raise ValueError("SRT trống.")
        speakers.split_tags(rows)
        cfg = self.translation
        label = tr.provider_label(cfg)
        cache = tr.Cache(rows,translation_cache_label(label,self.prompt,cfg.get("autoplay_model","")),share=False)
        result = tr.translate(rows,self.prompt,cfg,cache,log=self.log,cancel=cancel,
                              progress=lambda d,t:self.progress(100*d/max(1,t),"Dịch %d/%d câu" % (d,t)))
        if result.get("missing") or result.get("flagged"):
            problems = sorted(set(result.get("missing",[])) | set(result.get("flagged",[])))
            raise ValueError("Chưa dịch đủ hoặc còn chữ Trung: dòng "+", ".join(str(n) for n in problems[:24]))
        tmp, dest = job.folder/"dịch-tạm.srt", job.folder/"đã-dịch.srt"
        try:
            path, missed = tr.save_output(rows,cache,srt,label,path=str(tmp))
            done = srtio.load_srt(path)
            if missed or len(done)!=len(rows) or any(srtio.has_cjk(row["text"]) for row in done):
                raise ValueError("Bản dịch chưa đủ hoặc còn chữ Trung. Chưa tạo giọng.")
            os.replace(tmp,dest)
            return dest
        finally:
            tmp.unlink(missing_ok=True)

    def dub(self, job, srt, cancel):
        import engine, jobs, local_align, srtio, speakers
        p = job.state["preset"]
        voice = p["voice"]
        cues = srtio.load_srt(srt)
        media = local_align.probe(job.state["source"][0])
        rate = p["video_rate"]
        duration = media["dur"]/rate
        local_align.check_cues(cues,duration)
        if job.state.get("input_srt") and any(c["end"] > duration+.5 for c in cues):
            raise ValueError("SRT có mốc kết thúc vượt thời lượng video. Kiểm tra file và tốc độ lúc lấy phụ đề.")
        min_speed = min(.95,max(p["min_speed"],.1/rate)) if rate<1 else p["min_speed"]
        opts = dict(limit=250,trim=p["trim"],workers=3,max_speed=1.,min_gap=0.,fmt="wav",
            pitch=0.,link=p["pitch"],local_rate=True,voice_fx=p["filter"],clips=True,separate_only=True,
            local_layout=lambda placements:local_align.plan(placements,duration,min_speed,p["late"]))
        cues,_ = speakers.prepare(cues)
        if p.get("voices"):
            opts["voices"] = p["voices"]
        runner = engine.Engine(cancel=cancel.is_set)
        result = jobs.run_srt(runner,cues,voice,p["voice_rate"],str(job.folder),"giọng",opts,
                              self.progress,cancel.is_set,None)
        if result["stats"]["failed"]:
            raise ValueError("Còn câu chưa tạo được giọng; chưa xuất video.")
        target = job.folder/"giọng.json"
        atomic_json(target,{k:result[k] for k in ("dir","placements","local","mix")})
        return target

    def edit(self, job, manifest, cancel):
        import local_align
        src = job.state["source"][0]
        p = job.state["preset"]
        r = json.loads(Path(manifest).read_text(encoding="utf-8"))
        timing = r["local"]
        source = local_align.probe(src)
        draft = local_align.write_draft(r["dir"],src,source,r["mix"],timing["voice_end"],
            timing["cues"],p["source_gain"],p["voice_gain"],pieces=r["placements"],
            style=p.get("caption_style"),voice_name=p["voice_label"],speed=p["video_rate"],
            stretch=timing["items"] if timing["stretched"] else None,voice_rate=p["voice_rate"])
        dest = job.folder/"sẵn-sàng.autoedit.json"
        final=apply_layout(json.loads(Path(draft).read_text(encoding="utf-8")),p.get("layout",{}))
        if p.get("edit_voice_fx") in ("Ấm áp","Rõ lời"):
            for layer in final["audio"]:
                layer["voice_fx"]=p["edit_voice_fx"]
        atomic_json(dest,final)
        return dest

    def render(self, job, draft, cancel):
        import edit_export_ui, edit_render
        p = job.state["preset"]
        output = Path(p["output"]).resolve(strict=True)
        name = edit_export_ui.clean_name(Path(job.state["source"][0]).stem) or "Video"
        dest = output/(name+" đã xuất.mp4")
        for i in range(1,10000):
            if not dest.exists():
                break
            dest = output/("%s đã xuất (%d).mp4" % (name,i+1))
        else:
            raise ValueError("Thư mục có quá nhiều tệp trùng tên.")
        opts = dict(p.get("export",{}),fmt="mp4")
        project = edit_render.visible_project(json.loads(Path(draft).read_text(encoding="utf-8")))
        tmp = output/(".autostudio-"+uuid4().hex+".mp4")
        try:
            edit_render.render(self.ffmpeg,project,str(tmp),"Chỉ CPU" not in str(opts.get("encoder","")),self.log,cancel,opts)
            if cancel.is_set():
                return tmp
            problems = edit_render.check_output(self.ffmpeg,project,str(tmp),opts)
            if problems:
                raise ValueError("; ".join(problems))
            # Reserve destination without overwriting a previous export.
            with dest.open("xb"):
                pass
            try:
                os.replace(tmp,dest)
            except Exception:
                dest.unlink(missing_ok=True)
                raise
            return dest
        finally:
            tmp.unlink(missing_ok=True)
