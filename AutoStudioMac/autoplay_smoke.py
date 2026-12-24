"""Exercise and screenshot the actual Windows AutoStudio tab; no network or provider calls."""
import json
import os
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from PIL import Image,ImageDraw,ImageFont,ImageGrab
from app import App
from tkinter import messagebox
import edit_render as core
import theme
from autoplay import choices
from autoplay.tab import RoundedPanel, METHODS
from subvoice import store


def run(out):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        store.PROMPTS=str(Path(t)/"fixture-prompts.json")
        # This fixture contains no user data and no actual account.
        store.save_prompts([{"name":"Phim hiện đại","text":"Dịch tự nhiên."},
                            {"name":"Cổ trang · tiếng Việt","text":"Dịch cổ trang."}])
        for method in ("auto_scan","refresh_projects","startup_tasks","auto_update_check"):
            setattr(App,method,lambda self:None)
        def fail_dialog(title, detail, **kw):
            raise RuntimeError(f"{title}: {detail}")
        messagebox.showerror=fail_dialog
        app=App()
        try:
            app.lic_ok=lambda _:True
            app.show_tab("autoplay")
            app.update_idletasks()
            assert app.tab=="autoplay"
            p=app.views["autoplay"].page
            labels={"Nam Minh · Giọng mẫu":"test-voice-male","Hoài My · Giọng mẫu":"test-voice-female"}
            app._voice_by_label={k:SimpleNamespace(voice_type=v) for k,v in labels.items()}
            p.refresh_voices()
            p.voice_name.set("Nam Minh · Giọng mẫu")
            p.voice_rate.set("1,20"); p.voice_filter.set("Ngọt ngào")
            p.voice_pitch.set(False); p.speed.set("0,90×")
            assert METHODS["Bilibili (Bijian)"]=="bilibili"
            p.method.set("Jianying")
            api=next(k for k,v in p._translator_map.items() if v==("api","gemini"))
            p.translate_source.set(api);p.refresh_models(reset=True)
            p.ai_model.set("gemini-2.5-flash")
            p.prompt_name.set("Phim hiện đại")
            chosen=dict(res="720P",quality="Tùy chỉnh",custom_mbps=7.5,codec="HEVC (H.265)",fps=25,encoder=core.ENCODERS[0],jobs=4)
            p.apply_export_options(chosen);p.export_vars["custom_mbps"].set("7,5")
            p.font_name.set("Be Vietnam Pro")
            p.set_backdrop_width(65);p.backdrop_w.set(65)
            p.rounding.set(72);p.caption.set(core.ROUND_WHITE_LOOK);p.stroke.set(8)
            p.name.set("Kênh của tôi")
            from autoplay.presets import Presets
            p.store=Presets(Path(t)/"presets")
            p.save_preset()
            saved=p.store.get("Kênh của tôi")
            assert saved["translation_profile"]["prompt"]=="Phim hiện đại",saved
            assert saved["translation_profile"]["model"]=="gemini-2.5-flash"
            assert saved["video_rate"]==.9 and saved["voice_rate"]==1.2
            assert saved["filter"]=="Ngọt ngào" and saved["export"]==chosen
            # Clicking the real button must save for later without changing this job or its status.
            from autoplay.workflow import Workflow
            fixture=Path(t)/"active.mp4"
            fixture.write_bytes(b"storage-only fixture")
            p.job=Workflow.create(Path(t)/"jobs",fixture,saved)
            p.status.set("Nhận dạng — xong 10/39")
            p.busy=True
            try:
                p.voice_rate.set("1,35")
                p.save_preset_button.invoke()
                on_disk=Presets(Path(t)/"presets").get("Kênh của tôi")
                assert on_disk["voice_rate"]==1.35 and on_disk["export"]==chosen
                assert p.job.state["preset"]==saved
                assert p.status.get()=="Nhận dạng — xong 10/39"
                assert p.preset_status.get()=="Đã lưu"
            finally:
                p.busy=False
                p.job=None
            # Through the real tab: keep 0.9× for an original MP4, or 1× for a pre-retimed one.
            from unittest.mock import patch
            from autoplay.tab import SRT_MODES
            old_root, old_output = p.root, p.output.get()
            p.root=Path(t)/"srt-workspace"
            p.output.set(str(Path(t)/"exports"))
            p.select_source(fixture)
            srt=Path(t)/"da-dich.srt"
            srt.write_text("1\n00:00:00,000 --> 00:00:00,900\nXin chào.\n",encoding="utf-8")
            p.srt_mode.set(SRT_MODES[2])
            p.srt_path=str(srt)
            assert p.source_lock.protected
            assert p.recipe(for_run=True)["video_rate"]==.9
            p.srt_video_retimed.set(True)
            assert p.recipe(for_run=True)["video_rate"]==1.0
            assert not p.recipe(for_run=True)["translation_profile"]
            with patch.object(p,"privacy",return_value=True), patch.object(p,"ff",return_value="ffmpeg"), patch.object(p,"begin") as begin:
                p.go.invoke()
            begin.assert_called_once()
            assert p.job.state["input_srt"]=="translated"
            assert p.job.stages()==("translate","dub","edit","render")
            assert Path(p.job.state["steps"]["translate"][0]).read_bytes()==srt.read_bytes()
            p.remove_video()
            p.srt_mode.set(SRT_MODES[0])
            p.srt_video_retimed.set(False)
            p.root=old_root
            p.output.set(old_output)
            p.job=None
            p.voice_rate.set("1,20")
            p.save_preset_button.invoke()
            assert not p.bili_workers_row.winfo_manager()
            p.method.set("Bilibili (Bijian)")
            assert p.bili_workers_row.winfo_manager()=="pack"
            assert p.recipe()["extract_opts"]["workers"]==2
            p.name.set("Bilibili test")
            p.bili_workers.set("3")
            p.save_preset_button.invoke()
            p.bili_workers.set("1")
            p.load_preset()
            assert p.bili_workers.get()=="3" and p.recipe()["extract_opts"]["workers"]==3
            p.name.set("Kênh của tôi")
            p.load_preset()
            assert p.bili_workers.get()=="2" and not p.bili_workers_row.winfo_manager()
            assert "workers" not in p.recipe()["extract_opts"]
            p.apply_export_options(dict(res="4K",quality="Thấp",jobs=6))
            assert saved["layout"]["caption"]["bg_width"]==.65
            assert saved["layout"]["caption"]["font"]=="Be Vietnam Pro"
            assert saved["layout"]["caption"]["look"]==core.ROUND_WHITE_LOOK
            assert saved["layout"]["caption"]["outline_1080"]==8
            assert isinstance(p.caption_size_slider,theme.SeekBar)
            assert not p.auto_cleanup.get()
            p.apply_export_options(chosen)
            p.auto_cleanup.set(True)
            p.caption_px.set(81);p.set_caption_size(81);p.save_preset()
            p.auto_cleanup.set(False)
            p.caption_px.set(40);p.set_caption_size(40);p.load_preset()
            assert p.caption_px.get()==81 and p.recipe()["layout"]["caption"]["size"]==.075
            assert p.auto_cleanup.get() and p.recipe()["auto_cleanup"] is True
            p.stroke.set(1)
            p.ai_model.set("");p.prompt_name.set("Cổ trang · tiếng Việt");p.backdrop_w.set(10);p.load_preset()
            assert p.ai_model.get()=="gemini-2.5-flash" and p.prompt_name.get()=="Phim hiện đại"
            assert p.export_options()==chosen
            p.export_vars["encoder"].set(core.ENCODERS[1])
            assert p.export_jobs_picker.instate(("disabled",)) and p.export_options()["jobs"]==0
            p.export_vars["encoder"].set(core.ENCODERS[0])
            p.export_vars["custom_mbps"].set("nan")
            try:p.export_options()
            except ValueError:pass
            else:raise AssertionError("Invalid Mbps accepted")
            p.apply_export_options(chosen)
            assert round(p.backdrop_w.get())==65 and p.fixed.get()
            assert p.stroke.get()==8 and isinstance(p.stroke_slider,theme.SeekBar)
            p.backdrop_pad.set(2);p.set_backdrop_padding(2)
            assert not p.fixed.get() and p.recipe()["layout"]["caption"]["bg_pad"]==.02
            a={"look":core.ROUND_WHITE_LOOK}
            short0=core.caption_box(a,"Một câu",40,1000)[0]
            long0=core.caption_box(a,"Một câu dài hơn",40,1000)[0]
            a["bg_pad"]=.02
            short1=core.caption_box(a,"Một câu",40,1000)[0]
            long1=core.caption_box(a,"Một câu dài hơn",40,1000)[0]
            assert short1-short0==long1-long0==40 and short1<long1
            assert isinstance(p.progressbar,theme.GradBar) and isinstance(p.width_slider,theme.SeekBar)
            assert p.cget("bg")==theme.BG and p.panel_scroll.cget("bg")==theme.PANEL
            assert len(p.tiles)==len(core.BASIC_LOOKS)
            white=dict(p.tiles)[core.ROUND_WHITE_LOOK]
            assert int(white.grid_info()["columnspan"])==1
            assert any(white.itemcget(i,"text")=="Aa" for i in white.find_all() if white.type(i)=="text")
            sample=dict(p.layout["caption"],kind="text",start=0,end=1,text="Phụ đề")
            lines=[l for l in core.make_ass([sample],1920,1080).splitlines() if l.startswith("Dialogue:")]
            assert len(lines)==2 and r"\bord0" in lines[0] and r"\bord8.000" in lines[1]

            try: choices.display_speed("6.0")
            except ValueError: pass
            else: raise AssertionError("A 6× speed must not silently be rendered as 4×.")
            # A deliberately labelled preview fixture, not a real user video.
            img=Image.new("RGB",(1280,720),"#14243a")
            d=ImageDraw.Draw(img)
            for x in range(0,1280,42):
                d.line((x,0,x,720),fill="#1c314a",width=1)
            for y in range(0,720,42):
                d.line((0,y,1280,y),fill="#1c314a",width=1)
            d.rounded_rectangle((182,100,1098,606),radius=36,fill="#203752",outline="#426582",width=2)
            font=ImageFont.truetype(str(core.bundled_fonts()["Be Vietnam Pro"]),58)
            small=ImageFont.truetype(str(core.bundled_fonts()["Be Vietnam Pro"]),27)
            d.text((640,283),"AUTOSTUDIO",fill="#e8f3ff",font=font,anchor="mm")
            d.text((640,365),"Tạo video tự động",fill="#a5c9e0",font=small,anchor="mm")
            logo=Image.new("RGBA",(160,160))
            ld=ImageDraw.Draw(logo);ld.rounded_rectangle((0,0,159,159),radius=32,fill="#399bbc")
            ld.polygon([(57,39),(118,80),(57,121)],fill="#0f223a")
            lp=Path(t)/"logo.png";logo.save(lp)
            p.layout["logo"]=dict(path=str(lp),x=.87,y=.16,w=.12);p.logo_w.set(12)
            p.preview=img
            p.filename.set("Video mẫu · 1080p")
            p.sync_layers();p.paint()
            p._stage="translate";p.show_progress(64)
            p.status.set("Bản dựng mẫu · Đang dịch 64/100 câu")
            app.update();app.lift();app.attributes("-topmost",True);app.update()
            def capture(name):
                for _ in range(12):app.update();time.sleep(.025)
                x,y=app.winfo_rootx(),app.winfo_rooty()
                w,h=app.winfo_width(),app.winfo_height()
                shot=ImageGrab.grab(bbox=(x,y,x+w,y+h))
                assert shot.width>700 and shot.height>500
                assert len(shot.convert("RGB").getcolors(8) or [])!=1
                shot.save(out/name)
            p.panel_scroll.cv.yview_moveto(0)
            capture("AutoStudio-01-Dich-va-giong.png")
            assert isinstance(p.preview_panel,RoundedPanel)
            assert p.preview_panel.radius==theme.scaled_radius(12)
            assert p.preview_panel.outline.find_withtag("panel-border")
            p.panel_scroll.cv.yview_moveto(.40)
            def drag_to_center(key):
                p.selected.set(key);p.select_layer()
                box=next(bb for label,bb in p.boxes if label==key)
                a,b,c,d=box
                sx,sy=round((a+c)/2),round((b+d)/2)
                p.press(SimpleNamespace(x=sx,y=sy))
                assert p.drag and not p.drag[-1],key
                _,_,w,h=p.geom
                at=p.current()
                mx=sx+round((.5-at["x"])*w)
                my=sy+round((.5-at["y"])*h)
                p.move(SimpleNamespace(x=mx-14,y=my+2))
                assert p.current()["x"]!=.5 and p.current()["y"]==.5,key
                assert len(p.canvas.find_withtag("center-guide"))==1,key
                p.move(SimpleNamespace(x=mx+2,y=my-2))
                assert (p.current()["x"],p.current()["y"])==(.5,.5),key
                assert len(p.canvas.find_withtag("center-guide"))==2,key
            for key in ("Logo kênh","Vùng che 1"):
                if key.startswith("Vùng"):
                    p.add_mask()
                old=p.current().copy() if p.selected.get()==key else p.layout["logo"].copy()
                drag_to_center(key)
                p.release()
                assert not p.canvas.find_withtag("center-guide")
                p.current().update(old);p.paint()
            first=p.layout["masks"][0].copy()
            p.add_mask()
            p.canvas.focus_force();app.update()
            p.canvas.event_generate("<KeyPress-BackSpace>");app.update()
            assert p.layout["masks"]==[first] and p.selected.get()=="Phụ đề mới"
            p.selected.set("Vùng che 1");p.remove_mask()
            cap=p.layout["caption"]
            original_pos=(cap["x"],cap["y"])
            drag_to_center("Phụ đề mới")
            capture("AutoStudio-02-Phu-de-va-logo.png")
            p.release()
            assert not p.canvas.find_withtag("center-guide")
            cap["x"],cap["y"]=original_pos;p.paint()
            p.show_export()
            capture("AutoStudio-03-Tuy-chon-xuat.png")
            p.panel_scroll.cv.yview_moveto(0)
            p.ocr_button.invoke()
            app.update()
            assert p.ocr_mode and p.canvas.find_withtag("ocr-region")
            x,y,w,h=p.geom
            start=SimpleNamespace(x=round(x+.14*w),y=round(y+.76*h))
            end=SimpleNamespace(x=round(x+.88*w),y=round(y+.97*h))
            p.press(start);p.move(end);p.release(end)
            area=p.ocr_region
            assert area is not None and all(abs(a-b)<.005 for a,b in zip(area,(.14,.76,.88,.97)))
            p.ocr_button.invoke()
            p.save_preset();p.ocr_region=None;p.load_preset()
            assert p.ocr_region==area and p.recipe()["ocr_opts"]["region"]==area and not p.layout["masks"]
            p.method.set("Bilibili (Bijian)")
            assert p.recipe()["extract_opts"]["server"]=="bilibili"
            p.ocr_button.invoke()
            capture("AutoStudio-04-Chon-vung-OCR.png")
            p.ocr_button.invoke()

            from edit_fontpick import clean_names
            assert clean_names(["Bangers","Anton","UTM Cafeta"])==["Bangers","UTM Cafeta","Anton"]
            assert "UTM Cafeta" not in clean_names(["Bangers","Anton"])
            app.show_tab("edit")
            ed=app.views["edit"].page
            poster=Path(t)/"poster.png";img.save(poster)
            ed.p["clips"]=[dict(path=str(poster),**{"in":0.,"out":4.},max=10.,audio=False)]
            ed.p["layers"]=[dict(kind="text",sub=True,text="Phụ đề tiếng Việt",look=core.ROUND_WHITE_LOOK,
                        x=.5,y=.78,size=.058,font="Be Vietnam Pro",font_file="@Be Vietnam Pro",start=0.,end=2.),
                        dict(kind="text",sub=True,text="Câu tiếp theo",look=core.ROUND_WHITE_LOOK,x=.5,y=.78,
                        size=.058,font="Be Vietnam Pro",font_file="@Be Vietnam Pro",start=2.,end=4.)]
            ed.sel=("layers",0);ed.t=1.;ed.frame=img;ed.snap_link=True;ed.refresh()
            app.update()
            def preview_pixels():
                pic=ed.caption_photos[0]
                return app.tk.call(str(pic),"data","-format","png")
            before=preview_pixels()
            # A pending invalid time edit must never stop an independent font choice.
            ed.fields["end"].set("")
            ed.font_picker.pick("Times New Roman")
            app.update()
            current=ed.current()
            assert current["font"]=="Times New Roman" and Path(current["font_file"]).is_file()
            assert current["look"]==core.ROUND_WHITE_LOOK and current["end"]==2.
            assert ed.p["layers"][1]["font_file"]==current["font_file"] and ed.p["layers"][1]["end"]==4.
            # Fonts can have equal measured widths but different glyphs.
            assert core._wrap_face(current["font_file"],current["font"],24).getname()[0]=="Times New Roman"
            assert preview_pixels()!=before

            capture("AutoStudio-05-Edit-Font-Nen-Trang.png")
            # Complete an Automatic export while Edit is selected. The actual
            # root notice must be visible without switching tabs or taking a grab.
            video_dir=Path(t)/"thư mục xuất"
            video_dir.mkdir()
            out_mp4=video_dir/"Video mẫu đã xuất.mp4"
            out_mp4.write_bytes(b"smoke")
            opened=[]
            p.output.set(str(Path(t)/"thư mục khác"))
            p.open_local_path=opened.append
            p.q.put(("done",("review",None)));app.update()
            # Let the existing scheduler deliver these queued events.
            for _ in range(20):
                app.update();time.sleep(.015)
            assert not getattr(app,"_autoplay_export_notice",None),"preview is not a finished export"
            p.q.put(("done",("done",str(out_mp4))))
            stop=time.monotonic()+3
            while not getattr(app,"_autoplay_export_notice",None) and time.monotonic()<stop:
                app.update();time.sleep(.02)
            notice=app._autoplay_export_notice
            assert app.tab=="edit" and not p.winfo_viewable() and notice.winfo_viewable()
            assert notice.master is app and notice.grab_current() is None
            assert notice.path==out_mp4
            notice.open_folder_button.invoke();assert opened==[video_dir],opened
            capture("AutoStudio-06-Xuat-xong-o-tab-khac.png")
            notice.dismiss.invoke();app.update()
            assert not notice.winfo_exists()
            p.q.put(("done",("stopped","")))
            for _ in range(20):
                app.update();time.sleep(.015)
            assert not app._autoplay_export_notice.winfo_exists(),"cancel should not alert"

            (out/"ui-check.json").write_text(json.dumps({"source":"native Windows Tk","passed":True,
                "prompt":saved["translation_profile"]["prompt"],"model":saved["translation_profile"]["model"],
                "visual_presets":len(p.tiles),"video_rate":saved["video_rate"],"voice_rate":saved["voice_rate"],
                "center_guides":"caption, logo and mask verified","export":saved["export"],"rounded_panels":True,"caption_outline_1080":saved["layout"]["caption"]["outline_1080"],"uniform_aa_tiles":True,"ocr_region":area,"edit_white_system_font":"Times New Roman","cafeta_below_bangers":True,"format":"png"},ensure_ascii=False),encoding="utf-8")
        finally:
            app.destroy()


if __name__=="__main__":
    import sys
    run(sys.argv[1])
