"""Render the actual Tk Editor page with synthetic assets and capture its window."""
import copy,json,subprocess,sys,tempfile,time,tkinter as tk
from pathlib import Path
from types import SimpleNamespace
from tkinter import ttk
from PIL import Image,ImageDraw,ImageFont,ImageGrab
import edit_tab
import edit_render as ec
import tools

def main(target):
    dst=Path(target)
    dst.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        d=Path(t)
        base=Image.new("RGB",(1280,720),"#142442")
        pen=ImageDraw.Draw(base)
        for i in range(0,1280,60):pen.line((i,0,i,720),fill="#213756",width=1)
        for i in range(0,720,60):pen.line((0,i,1280,i),fill="#213756",width=1)
        pen.rounded_rectangle((105,104,1175,604),radius=48,fill="#233b61",outline="#406286",width=3)
        installed=ec.bundled_fonts()
        assert {"Bangers","Be Vietnam Pro","Anton","Montserrat","Montserrat ExtraBold","Oswald"}<=set(installed),installed
        big=ImageFont.truetype(str(installed["Bangers"]),101)
        small=ImageFont.truetype(str(installed["Be Vietnam Pro"]),28)
        pen.text((640,280),"AUTOSTUDIO",anchor="mm",font=big,fill="#eaf5fa")
        pen.text((640,382),"Dựng video, lồng tiếng và phụ đề",anchor="mm",font=small,fill="#a9d7e4")
        pen.text((640,563),"Phụ đề cũ trên video",anchor="mm",font=small,fill="#bccfe6")
        img=d/"01-Nen-video-mau.png"
        base.save(img)
        logo=Image.new("RGBA",(128,128))
        g=ImageDraw.Draw(logo)
        g.rounded_rectangle((1,1,126,126),radius=31,fill="#49dbc0")
        g.polygon([(48,34),(93,64),(48,94)],fill="#163349")
        lp=d/"Logo-kenh.png";logo.save(lp)
        root=tk.Tk()
        root.title("Auto Studio · Edit  |  Bản dựng mẫu")
        W=max(910,min(1420,root.winfo_screenwidth()-36))
        H=max(560,min(820,root.winfo_screenheight()-107))
        root.geometry(f"{W}x{H}+15+15");root.configure(bg=edit_tab.BG)
        page=edit_tab.Page(root,SimpleNamespace());page.pack(fill="both",expand=True)
        # The class policy is shared by every AutoStudio dropdown, not only Edit.
        combo=ttk.Combobox(root,values=("A","B","C"),state="readonly")
        combo.current(1);combo.place(x=185,y=26);root.update();combo.focus_force()
        combo.event_generate("<MouseWheel>",delta=-120);root.update()
        assert combo.get()=="B",combo.get()
        assert root.tk.call("bind","ComboboxListbox","<ButtonRelease-1>"),"open dropdown still selects"
        combo.destroy()
        # Phuong tien that (neu co ffmpeg) de timeline ve dai hinh thu nho va song am nhu nguoi dung thay.
        ff=tools.find_ffmpeg();vid=None;wav=d/"Giong-doc-TTS.wav"
        if ff:
            vid=d/"Clip-quay-thu.mp4"
            subprocess.run([ff,"-v","error","-y","-f","lavfi","-i","testsrc2=duration=12:size=480x270:rate=15","-pix_fmt","yuv420p","-c:v","libx264",str(vid)],check=True)
            subprocess.run([ff,"-v","error","-y","-f","lavfi","-i","aevalsrc=sin(2*PI*220*t)*abs(sin(2*PI*1.3*t))*(0.55+0.45*sin(2*PI*0.23*t)):d=17.4:s=16000","-c:a","pcm_s16le",str(wav)],check=True)
        page.p["clips"]=[dict(path=str(img),**{"in":0.,"out":11.},max=3600.,audio=False),
                         dict(path=str(vid or img),**{"in":0.,"out":7.},max=12. if vid else 3600.,audio=False)]
        page.p["audio"]=[dict(kind="audio",path=str(wav),start=.2,end=17.6,raw=17.4,gain=1,speed=1,pitch=False)]
        page.p["layers"]=[
            dict(kind="image",path=str(lp),start=0,end=18,x=.89,y=.18,w=.15,h=.17),
            dict(kind="blur",start=0,end=18,x=.5,y=.875,w=.62,h=.12,strength=21),
            dict(kind="text",text="Một timeline, một lần xuất",font="Be Vietnam Pro",font_file="@Be Vietnam Pro",look="Trắng · nền tím",start=1,end=8,x=.5,y=.88,size=.042),
            dict(kind="text",text="Kéo thả ảnh, chữ và vùng mờ",font="Bangers",font_file="@Bangers",look="Vàng nổi",start=8,end=17,x=.5,y=.87,size=.055)]
        page.sel=("layers",2);page.t=3.8
        page.message.set("Bản dựng mẫu · Kéo trực tiếp trong khung xem · Chữ tiếng Việt đầy đủ.")
        page.refresh()
        deadline=time.monotonic()+10
        while page.frame is None and time.monotonic()<deadline:
            root.update();time.sleep(.04)
        assert page.frame is not None, "Preview did not load its image"
        assert len(page.media_list.get_children())==7
        assert page.seek.cget("to")>=18
        assert page.fields["font"].get()=="Be Vietnam Pro"
        assert page.text_box.cget("wrap")=="word" and int(page.text_box.cget("height"))==4
        original=page.fields["text"].get()
        long_line="Đây là câu phụ đề rất dài để đọc rõ trong bảng thuộc tính. "*3
        page.text_box.focus_force();root.update();saved_zoom=page.tzoom
        page.text_box.delete("1.0","end");page.text_box.insert("1.0",long_line);root.update()
        assert page.text_box.winfo_width()>page.inspect_rows["text"].winfo_width()*.8
        assert page.text_box.count("1.0","end-1c","displaylines")[0]>1
        assert 4<int(page.text_box.cget("height"))<=9
        assert page.fields["text"].get()==long_line
        page.text_box.event_generate("<KeyPress>",keysym="z");root.update()
        assert page.tzoom==saved_zoom and "z" in page.text_box.value()
        page.fields["text"].set(original);root.update()
        assert page.text_box.value()==original and int(page.text_box.cget("height"))==4
        root.update_idletasks();root.lift();root.update()
        page.zoom_timeline(1.35)
        assert page.tzoom>1
        page.reset_timeline();root.update()
        # Normal (non-maximized) window: Z/X zoom exactly once, don't edit
        # the project, and are not intercepted while typing in a text entry.
        assert root.state()=="normal"
        zx_project=copy.deepcopy(page.p);zx_head=page.t
        for widget in (page.timeline,page.preview):
            widget.focus_force();root.update()
            z0=page.tzoom
            widget.event_generate("<KeyPress>",keysym="z");root.update()
            assert abs(page.tzoom-z0*edit_tab.ZOOM_STEP)<1e-6
            page.timeline.event_generate("<KeyPress>",keysym="x");root.update()
            assert abs(page.tzoom-z0)<1e-6
        edit_entry=tk.Entry(page);edit_entry.place(x=3,y=3,width=100,height=24);edit_entry.lift()
        root.update();edit_entry.focus_force();root.update()
        edit_entry.event_generate("<KeyPress>",keysym="z");root.update()
        edit_entry.event_generate("<KeyPress>",keysym="x");root.update()
        assert edit_entry.get()=="zx" and abs(page.tzoom-z0)<1e-6
        edit_entry.destroy();page.timeline.focus_force();root.update()
        assert page.p==zx_project and page.t==zx_head
        # Actual canvas input: stretch a source-preserving clip, paste at playhead,
        # and undo both without shifting the review narration or any overlay.
        root.update()
        box=next(b for b in page.tboxes if b[0]==("clips",1))
        _,x,y,x2,y2,_=box;my=int((y+y2)/2);mx=int(x2-3)
        saved=copy.deepcopy(page.p)
        page.timeline.event_generate("<ButtonPress-1>",x=mx,y=my)
        assert page.drag and page.drag[0]=="clip_edge",page.drag
        page.timeline.event_generate("<B1-Motion>",x=mx+int(page.tscale),y=my,state=0x100)
        page.timeline.event_generate("<ButtonRelease-1>",x=mx+int(page.tscale),y=my)
        root.update()
        assert page.p["clips"][1]["out"]>saved["clips"][1]["out"]+.7,page.p["clips"][1]
        assert page.p["audio"]==saved["audio"] and page.p["layers"]==saved["layers"]
        page.timeline.focus_force();root.update()
        page.timeline.event_generate("<Control-KeyPress-c>");root.update()
        assert len(page._clip_clipboard)==1
        page.scrub(11.);root.update()
        page.timeline.event_generate("<Control-KeyPress-v>");root.update()
        assert len(page.p["clips"])==3 and page.p["clips"][1]["path"]==saved["clips"][1]["path"]
        assert page.p["audio"]==saved["audio"] and page.p["layers"]==saved["layers"]
        page.do_undo();page.do_undo();root.update()
        assert page.p==saved
        page.sel=("layers",2);page.t=3.8;page.refresh()
        assert len(page.tiles)==len(ec.LOOKS)+1 and page.tiles[0][0]=="⊘"          # o «⊘ Bỏ» dau luoi kieu chu
        assert len(page.dock.panes())==2 and len(page.sides.panes())==3
        before=page.preview.winfo_width(); x,_=page.sides.sash_coord(0)
        page.sides.sash_place(0,x+30,0);root.update()
        assert page.preview.winfo_width()!=before,"Horizontal splitter failed"
        before=page.preview.winfo_height(); _,y=page.dock.sash_coord(0)
        page.dock.sash_place(0,0,y-34);root.update()
        assert page.preview.winfo_height()!=before,"Vertical splitter failed"
        page.focus_layout();root.update()
        assert len(page.sides.panes())==1
        page.reset_layout();root.update()
        assert len(page.sides.panes())==3
        # Actual Tk smoke: undock, resize and dock without altering the draft or its timestamps.
        inline=page.preview;orig=page.t
        page.float_player();root.update()
        floating=page.player_window
        assert floating is not None and floating.winfo_ismapped() and page.preview is not inline
        assert page.t==orig and float(page.seek.cget("to"))>=18
        player_width=page.preview.winfo_width()
        floating.geometry(f"{floating.winfo_width()-45}x{floating.winfo_height()-30}")
        for _ in range(12):
            root.update();time.sleep(.02)
            if page.preview.winfo_width()!=player_width:break
        assert page.preview.winfo_width()!=player_width, "Floating player did not resize"
        page.scrub(5.0);root.update()
        floating.tk.call(floating.protocol("WM_DELETE_WINDOW"))   # same action as the OS close button
        root.update()
        assert page.player_window is None and page.preview is inline and page.preview.winfo_ismapped() and page.t==5.
        page.scrub(orig);root.update()
        choice=page.p["layers"][2];other=page.p["layers"][3]
        remembered=(other["font"],other["start"],other["end"],other["x"],other["y"])
        page.choose_preset("Đỏ · viền trắng")
        assert choice["look"]=="Đỏ · viền trắng" and other["look"]=="Vàng nổi"
        page.preset_all()
        assert all(layer["look"]=="Đỏ · viền trắng" for layer in page.p["layers"] if layer["kind"]=="text")
        assert (other["font"],other["start"],other["end"],other["x"],other["y"])==remembered
        page.do_undo();page.do_undo()
        page.sel=("layers",2);page.refresh();root.update()
        assert page.palette_box.winfo_ismapped()
        assert page.inspect_actions.winfo_ismapped() and not page.apply_button.winfo_ismapped()          # 2.6.38: khong con nut «Lưu» (moi o tu ap, tu luu)
        need,have=page.inspector_body.winfo_reqheight(),page.scroll_view.winfo_height()           # bang chinh dai hon khung thi phai co thanh cuon
        assert page.scroll_bar.winfo_ismapped()==(need>have+1),(need,have,page.scroll_bar.winfo_ismapped())
        page.scroll_view.yview_moveto(1.);root.update()
        last=max((r for r in page.inspect_rows.values() if r.winfo_ismapped()),key=lambda r:r.winfo_rooty())       # hang cuoi cua tab «Văn bản» (hoat anh nam o tab «Hoạt ảnh»)
        assert last.winfo_ismapped() and last.winfo_rooty()+last.winfo_height()<=page.scroll_view.winfo_rooty()+page.scroll_view.winfo_height()+3,"last inspector row is not reachable"
        page.scroll_view.yview_moveto(0.);root.update()
        assert page.inspect_rows["size"].winfo_ismapped() and page.inspect_rows["opacity"].winfo_ismapped() and page.pair_halves["start"][0].winfo_ismapped()
        layer=page.p["layers"][2];keep=dict(layer)
        page.fields["size"].set("9");page.fields["opacity"].set("50")
        assert page.apply()
        assert abs(page.p["layers"][2]["size"]-.09)<1e-6 and page.p["layers"][2]["opacity"]==.5, page.p["layers"][2]
        page.fields["opacity"].set("100");assert page.apply()
        assert "opacity" not in page.p["layers"][2]
        page.fields["opacity"].set("150")
        try:
            page.err=lambda e:None
            assert not page.apply()
        finally:
            del page.err
        page.do_undo();page.do_undo();page.refresh();root.update()
        assert page.p["layers"][2]==keep, (page.p["layers"][2],keep)
        assert page.timeline.winfo_height()>=130, page.timeline.winfo_height()
        if vid:                                                    # timeline kieu CapCut: hinh thu nho cho clip, song am cho audio
            deadline=time.monotonic()+25
            def wave_items():return [i for i in page.timeline.find_all() if page.timeline.type(i)=="polygon" and len(page.timeline.coords(i))>=100]
            while time.monotonic()<deadline:
                root.update();page.draw_timeline()
                if len(page._tl_photos)>=2 and wave_items():break
                time.sleep(.2)
            assert len(page._tl_photos)>=2, ("timeline thumbnails missing",len(page._tl_photos))
            assert wave_items(), "timeline waveform missing"
            assert any(b[0]==("clips",1) for b in page.tboxes) and any(b[0]==("audio",0) for b in page.tboxes)
            # khung timeline kieu CapCut: icon dau hang bam duoc (an / khoa / tat tieng), hoan tac / lam lai, phim tat
            page.draw_timeline();root.update()
            assert len(page.tlheads)==12,len(page.tlheads)
            def press_head(r,f):
                h=[h for h in page.tlheads if h[0]==r and h[1]==f][0]
                page.t_press(SimpleNamespace(x=(h[2]+h[4])/2,y=(h[3]+h[5])/2));root.update()
            press_head(3,"hide");assert ec.lane_flag(page.p,3,"hide"),page.p.get("lanes")
            press_head(4,"mute");press_head(0,"lock");assert ec.lane_flag(page.p,4,"mute") and ec.lane_flag(page.p,0,"lock")
            assert ec.visible_project(page.p) is not page.p and not any(l["kind"]=="text" for l in ec.visible_project(page.p)["layers"])
            page.draw();page.draw_timeline();root.update()
            page.do_undo();page.do_undo();page.do_undo();root.update()
            assert "lanes" not in page.p,page.p.get("lanes")
            page.do_redo();root.update();assert ec.lane_flag(page.p,3,"hide")
            page.do_undo();root.update()
            page.zoom_timeline(3.0);page.draw_timeline();root.update()          # phong to: co thanh cuon ngang o day, keo de lia
            assert page._hbar is not None and page._hbar[3]-page._hbar[1]>=8,page._hbar
            l0=page.tleft;bx0,by0,bx1,by1,tx0,tx1=page._hbar
            page.t_press(SimpleNamespace(x=(tx0+tx1)/2,y=by0+6));page.t_motion(SimpleNamespace(x=(tx0+tx1)/2+60,y=by0+6));page.release(SimpleNamespace());root.update()
            assert page.tleft>l0,(l0,page.tleft)
            page.reset_timeline();root.update();assert page._hbar is None
            assert page.timeline.bind("<KeyPress>") and page.preview.bind("<KeyPress>")        # moi phim (Delete / Q / W / S / Ctrl+Z / Ctrl+Y...) di qua bang phim tat gan lai duoc (edit_keys)
            for k in ("delete","cut_head","cut_tail","split","undo","redo"):
                assert page.keys.text(k),k
            # Z / X THAT qua he thong su kien cua Tk (khong goi ham truc tiep): trong timeline, trong khung xem, va khi tieu diem dang o o chon san
            import tkinter as _tk
            page.reset_timeline();root.update();z0=page.tzoom
            page.timeline.focus_force();root.update()
            page.timeline.event_generate("<KeyPress>",keysym="z");root.update();assert page.tzoom>z0*1.4,("Z trong timeline",z0,page.tzoom)
            page.timeline.event_generate("<KeyPress>",keysym="x");root.update();assert abs(page.tzoom-z0)<1e-6,("X trong timeline",page.tzoom)
            page.preview.focus_force();root.update()
            page.preview.event_generate("<KeyPress>",keysym="z");root.update();assert page.tzoom>z0*1.4,("Z trong khung xem",page.tzoom)
            page.preview.event_generate("<KeyPress>",keysym="X");root.update();assert abs(page.tzoom-z0)<1e-6,("X hoa",page.tzoom)
            page.timeline.event_generate("<KeyPress>",keysym="asciitilde");root.update();assert page.snap_link is False;page.toggle_snap("link");assert page.snap_link is True
            ghost=_tk.Entry(root);ghost.pack();root.update();ghost.focus_force();root.update();ghost.pack_forget();root.update()    # o nhap cua trang khac vua bi an nhung con giu tieu diem
            page.on_show();root.update();time.sleep(.1);root.update()
            page.timeline.event_generate("<KeyPress>",keysym="z");root.update();assert page.tzoom>z0*1.4,("Z sau khi o nhap an",page.tzoom,root.focus_get())
            # Bo go (IME) tren Windows that: goi he thong phai thanh cong; tieu diem o timeline -> tat, o o nhap -> bat, roi trang khac -> bat
            _et=edit_tab
            if sys.platform=="win32":
                assert _et.ime_enable(root,False) is True,"ImmAssociateContextEx (tat)";assert _et.ime_enable(root,True) is True,"ImmAssociateContextEx (bat)"
                page._ime_on=None;page.timeline.focus_force();root.update();page._ime_sync();assert page._ime_on is False and page._ime_ok is True,("tat bo go o timeline",page._ime_on,page._ime_ok)
                ent=_tk.Entry(root);ent.place(x=2,y=2,width=160,height=26);ent.lift();root.update();ent.focus_force();root.update();time.sleep(.05);root.update();page._ime_sync()
                assert page._ime_on is True,("bat bo go o o nhap",page._ime_on,root.focus_get());ent.destroy();page.timeline.focus_force();root.update();page._ime_sync();assert page._ime_on is False
                _et.ime_enable(root,True);page._ime_on=True
            # ← → dich vach phat 10 khung (nhu CapCut), Shift + ← → nhich 1 khung, C ve dau (phim THAT qua he thong su kien cua Tk)
            page.reset_timeline();root.update();page.t=3.;page.timeline.focus_force();root.update();fps=int(page.p.get("fps",30));jf=page.jump_frames_now()
            page.timeline.event_generate("<KeyPress>",keysym="Right");root.update();assert abs(page.t-(3+jf/fps))<1e-6,("mui ten phai",page.t)
            page.timeline.event_generate("<KeyPress>",keysym="Left");page.timeline.event_generate("<KeyPress>",keysym="Left");root.update();assert abs(page.t-(3-jf/fps))<1e-6,("mui ten trai",page.t)
            page.preview.focus_force();root.update();page.preview.event_generate("<KeyPress>",keysym="Right",state=1);root.update();assert abs(page.t-(3-jf/fps+1/fps))<1e-6,("Shift + mui ten",page.t,jf)
            page.preview.event_generate("<KeyPress>",keysym="c");root.update();assert page.t==0.,("phim C ve dau",page.t)
            # nut «Xoa ban dung» tren Tk that (trang phu, khong dong vao ban dung dang thu)
            import copy as _copy
            from unittest import mock as _mock
            pg2=edit_tab.Page(root,SimpleNamespace());pg2.p["clips"].append(dict(path="/x/a.mp4",**{"in":0.,"out":9.},max=30.,audio=True));pg2.p["layers"].append(dict(kind="text",text="a",start=0,end=2,x=.5,y=.8,size=.05,font="Be Vietnam Pro"))
            keep=_copy.deepcopy(pg2.p)
            with _mock.patch.object(edit_tab.messagebox,"askyesno",return_value=True):pg2.clear_project()
            assert not pg2.p["clips"] and not pg2.p["layers"] and pg2.p["size"]==keep["size"],pg2.p
            pg2.do_undo();assert pg2.p==keep,"Hoan tac sau khi xoa ban dung"
            pg2.destroy()
            # thoat luc dang xuat / chua luu: ban dung tu luu ra o dia, dong app khong chan, mo lai nap lai dung ban dung
            import tempfile as _tf
            _af=Path(_tf.mkdtemp())/"auto.autoedit.json";_orig_af=edit_tab.Page.autosave_file;edit_tab.Page.autosave_file=staticmethod(lambda:_af)
            try:
                pg3=edit_tab.Page(root,SimpleNamespace());pg3._auto_ready=True;pg3.p["clips"].append(dict(path="/x/a.mp4",**{"in":0.,"out":9.},max=30.,audio=True))
                assert pg3.autosave_now() and _af.is_file(),"tu luu ban dung"
                pg3.rendering=True
                with _mock.patch.object(edit_tab.messagebox,"askyesno",return_value=True):assert pg3.can_close() is True,"dong app luc dang xuat"
                pg3.rendering=False;pg3.shutdown();pg3.destroy()
                pg4=edit_tab.Page(root,SimpleNamespace());assert pg4.restore_autosave() and len(pg4.p["clips"])==1 and "version" not in pg4.p,"nap lai ban dung sau khi thoat";pg4.destroy()
            finally:edit_tab.Page.autosave_file=staticmethod(_orig_af)
            # thanh tien do xuat: bo tron + chuyen mau (ve bang anh), chua biet % thi chay qua lai, co % thi dac theo gia tri
            page._bar_show("Xuất thử");root.update();time.sleep(.12);root.update()
            assert page.bar_pb.winfo_class()=="Canvas" and page.bar_pb.cget("mode")=="indeterminate" and page.bar_pb.find_all(),"thanh tien do chay qua lai"
            page._bar_set(40);root.update()
            assert page.bar_pb.cget("mode")=="determinate" and any(page.bar_pb.type(i)=="image" for i in page.bar_pb.find_all()),"thanh tien do co %"
            page._bar_hide();root.update()
            # hop nhap chu RONG, nam GIUA cua so app, nen theo giao dien; Enter tra ve chu, Esc huy; hop nhap so bao loi ngay trong hop
            import edit_ask
            def _drive(kind,fn,text):
                box=[]
                def go():
                    d=[w for w in root.winfo_children() if isinstance(w,edit_ask.Ask)][0];root.update()
                    ax,ay,aw,ah=root.winfo_rootx(),root.winfo_rooty(),root.winfo_width(),root.winfo_height()
                    assert d.winfo_width()>=(480 if kind=="t" else 400) and (kind=="n" or d.entry.winfo_width()>=420),("hop nhap hep",d.winfo_width(),d.entry.winfo_width())
                    assert ax<=d.winfo_rootx() and d.winfo_rootx()+d.winfo_width()<=ax+aw+2 and ay<=d.winfo_rooty() and d.winfo_rooty()+d.winfo_height()<=ay+ah+2,("hop nhap ngoai app",d.winfo_geometry(),root.winfo_geometry())
                    assert abs((d.winfo_rootx()+d.winfo_width()/2)-(ax+aw/2))<aw*.15,"hop nhap khong o giua"
                    assert str(d.entry.cget("bg")).lower()==edit_tab.T.INPUT.lower(),"o nhap khong theo nen app"
                    d.var.set(text);root.update()
                    if kind=="m":
                        assert d.entry.cget("wrap")=="word" and int(d.entry.cget("height"))==5
                        assert d.entry.value()==text
                        d.entry.mark_set("insert","end-1c")
                        d.entry.event_generate("<Return>");root.update()
                        assert d.winfo_exists() and d.entry.value()==text+"\n"
                        d.entry.insert("end","Dòng tiếp theo");d.entry.event_generate("<Control-Return>")
                    elif text=="@esc":d.cancel()
                    else:d.ok()
                root.after(200,go);box.append(fn());return box[0]
            assert _drive("t",lambda:edit_ask.ask_text(page,"Chữ mới","Nhập chữ cần hiển thị:"),"Xin chào việt nam")=="Xin chào việt nam"
            assert _drive("t",lambda:edit_ask.ask_text(page,"Chữ mới","Nhập chữ cần hiển thị:"),"@esc") is None
            assert _drive("m",lambda:edit_ask.ask_text(page,"Chữ mới","Nhập chữ cần hiển thị:",multiline=True),"Dòng đầu")=="Dòng đầu\nDòng tiếp theo"
            assert _drive("n",lambda:edit_ask.ask_number(page,"Âm gốc","Âm lượng:",.25,0,2),"0,75")==.75
            # o chon font kieu CapCut: bam vao o hien danh sach (khong mui ten), tim kiem, bam font la chon + ap vao lop chu
            n_txt=len(page.p["layers"]);page.t=1.;page.layer("text",dict(text="font thu",font="Be Vietnam Pro",font_file="@Be Vietnam Pro",look=ec.PLAIN_LOOK,x=.5,y=.8,size=.06),length=3.);root.update()
            assert page.p["layers"][-1]["look"]==ec.PLAIN_LOOK and page.sel==("layers",len(page.p["layers"])-1),page.sel
            fp=page.font_picker;page.inspect();root.update()
            assert fp.winfo_ismapped() and fp.winfo_class()=="Frame",fp.winfo_class()
            fp.label.event_generate("<Button-1>");fp.label.event_generate("<ButtonRelease-1>");root.update();assert fp.pop is not None and fp.pop.winfo_viewable(),"danh sach font khong mo"
            fp.search.focus_force();root.update();fp.query.set("anton");root.update();assert fp.items==["Anton"],fp.items
            fp.query.set("");root.update();assert len(fp.items)>=5 and "Anton" in fp.items
            fp.hover=fp.items.index("Anton");fp.top=edit_fontpick_first(fp);fp._draw();root.update()
            yy=(fp.hover-fp.top)*34+12;fp.cv.event_generate("<Button-1>",x=60,y=yy);fp.cv.event_generate("<ButtonRelease-1>",x=60,y=yy);root.update()          # chon luc tha chuot (keo thi la cuon)
            assert fp.pop is None and page.p["layers"][-1]["font"]=="Anton" and page.p["layers"][-1].get("font_file")=="@Anton",(page.p["layers"][-1],fp.var.get())
            fp.label.event_generate("<Button-1>");fp.label.event_generate("<ButtonRelease-1>");root.update();fp.label.event_generate("<Button-1>");fp.label.event_generate("<ButtonRelease-1>");root.update();assert fp.pop is None,"bam lan hai khong dong danh sach"
            # thanh keo Do mo: keo la ap ngay, mot lan keo = mot buoc Ctrl+Z
            sl=page.slide_vars["opacity"];bar=[w for w in page.inspect_rows["opacity"].winfo_children() if w.winfo_class()=="Canvas"][0];root.update()
            u0=len(page.undo);w_=bar.winfo_width();bar.event_generate("<Button-1>",x=int(w_*.35),y=11);bar.event_generate("<B1-Motion>",x=int(w_*.55),y=11);root.update()
            assert page.p["layers"][-1].get("opacity",1)<.95 and len(page.undo)==u0+1,(page.p["layers"][-1].get("opacity"),len(page.undo)-u0)
            bar.event_generate("<ButtonRelease-1>",x=int(w_*.55),y=11);root.update();page.do_undo();root.update();assert "opacity" not in page.p["layers"][-1],"Ctrl+Z thanh keo"
            page.remove();root.update()
            page.layer("text",dict(text="Nền trắng bo góc",font="Be Vietnam Pro",font_file="@Be Vietnam Pro",look=ec.PLAIN_LOOK,x=.5,y=.8,size=.06),length=3.)
            page.choose_preset(ec.ROUND_WHITE_LOOK);root.update()
            assert page.inspect_rows["bg_round"].winfo_ismapped()
            r0=len(page.undo)
            page.slide_vars["bg_round"].set(85);root.update()
            assert page.current()["bg_round"]==85 and len(page.undo)==r0+1
            page.slider_done("bg_round");root.update()
            shot(root,dst.with_name("Edit-caption-round.png"))
            page.remove();root.update()
            page.reset_timeline();root.update()
            page.draw_timeline();root.update()
            total,span=page._t_window();assert span>=float(page.seek.cget("to"))*1.05,(total,span)         # cuoi timeline con cho trong
            page.timeline.event_generate("<MouseWheel>",delta=-120,x=400,y=60);page.timeline.event_generate("<Control-MouseWheel>",delta=120,x=400,y=60);root.update()
            page.reset_timeline();root.update()
            h0=page.preview.winfo_height()
            # xem co tieng: bam xem -> tron tieng -> chay; bam lan nua -> dung va don tep tam
            page.t=2.0;page.toggle_play()
            deadline=time.monotonic()+25
            while page.play_start is None and time.monotonic()<deadline:
                root.update();time.sleep(.05)
            assert page.play_start is not None,"play did not start"
            assert page.tc_now.cget("text")[:2]=="00" and page.tc_total.cget("text").startswith("/ 00:18"),(page.tc_now.cget("text"),page.tc_total.cget("text"))
            page.toggle_play();root.update()
            assert page.play_start is None and page.play_token is None and page._audio is None
            # nhieu anh / video chong cung mot cho: them 2 tep cung luc, hoan tac tron mot lan
            n=len(page.p["layers"]);page.add_overlays([str(vid),str(lp)]);root.update()
            assert [l["kind"] for l in page.p["layers"][n:]]==["video","image"],[l["kind"] for l in page.p["layers"][n:]]
            assert page.p["layers"][n]["audio"] is False and page.p["layers"][n]["gain"]==0
            for _ in range(10):
                root.update();page.draw(request=False);page.draw_timeline();time.sleep(.15)
            page.sel=("layers",n);page.refresh();root.update()
            assert page.inspect_rows["gain"].winfo_ismapped() and not page.inspect_rows["anim_in"].winfo_ismapped()
            page.do_undo();root.update()
            assert len(page.p["layers"])==n
            for _ in range(20):root.update();page.draw_timeline()
            assert page.preview.winfo_height()>=h0-70,("timeline kept growing, preview shrank",h0,page.preview.winfo_height())
        assert page.timeline.winfo_rooty()+page.timeline.winfo_height()<=root.winfo_rooty()+root.winfo_height()
        page.sel=("layers",0);page.refresh();root.update()
        assert not page.palette_box.winfo_ismapped()
        page.sel=("layers",2);page.refresh();root.update()
        W=root.winfo_width();H=root.winfo_height()
        try:
            x,y=root.winfo_rootx(),root.winfo_rooty()
            ImageGrab.grab(bbox=(x,y,x+W,y+H)).save(dst)
        except OSError:
            # A non-interactive runner can smoke-test Tk even if screenshots are disabled.
            pass
        page.sel=("layers",2);page.refresh();root.update()
        page.fields["font"].set("Montserrat ExtraBold")
        assert page.apply()
        assert page.p["layers"][2].get("font_file")=="@Montserrat ExtraBold"
        shot(root,dst.with_name("Edit-Montserrat-ExtraBold.png"))
        page.do_undo();root.update()
        page.sel=("audio",0);page.refresh();root.update()
        assert page.inspect_rows["voice_fx"].winfo_ismapped()
        assert page.voice_listen.winfo_ismapped() and page.voice_all.winfo_ismapped()
        assert page.inspect_rows["semitones"].winfo_ismapped() and page.inspect_actions.winfo_ismapped()
        assert page.fields["voice_fx"].get()=="Không"
        before=dict(page.p["audio"][0])
        for key in ec.VOICE_CHOICES[1:]:
            page.fields["voice_fx"].set(key)
            assert page.apply()
            rec=page.p["audio"][0]
            assert rec["voice_fx"]==key
            assert {k:v for k,v in rec.items() if k!="voice_fx"}==before
        page.fields["voice_fx"].set("Ngọt ngào")
        assert page.apply()
        shot(root,dst.with_name("Edit-voice-presets.png"))
        page.fields["voice_fx"].set("Không")
        assert page.apply() and page.p["audio"][0]==before
        extra=check_stickers_and_export(root,page,dst,d)
        extra["voice_presets"]=list(ec.VOICE_CHOICES[1:])
        dst.with_suffix(dst.suffix+".ok").write_text(json.dumps({"media":7,"duration":18,"fonts":list(installed),"presets":12,"side_split":True,"timeline_split":True,"window":[W,H],**extra},ensure_ascii=False),encoding="utf-8")
        root.destroy()

def shot(win,path):
    """Chup mot cua so con (bang nhan dan, hop thoai xuat); may khong chup duoc thi bo qua."""
    try:
        win.update_idletasks();win.lift();win.update();time.sleep(.25);win.update()
        x,y=win.winfo_rootx(),win.winfo_rooty()
        ImageGrab.grab(bbox=(x,y,x+win.winfo_width(),y+win.winfo_height())).save(path)
        return True
    except Exception:
        return False

def check_stickers_and_export(root,page,dst,d):
    """Bang nhan dan, them nhan dan + hieu ung, cum Like-Dang ky-Chuong, hop thoai Xuat video kieu CapCut."""
    import copy
    import edit_export_ui,edit_stickers as E
    out={}
    # ---- bang nhan dan
    assert len(E.ids())>=200,len(E.ids())
    page.t=2.0
    page.open_stickers();root.update()
    panel=page._sticker_panel
    assert panel.winfo_exists()
    assert len(panel.inner.winfo_children())>=20,"Sticker grid is empty"
    for cat in panel.cats[:-1]:
        panel.pick_cat(cat);root.update()
        assert panel.items(),cat
        assert len(panel.inner.winfo_children())==len(panel.items()),cat
    panel.pick_cat("Mạng xã hội");root.update()
    panel.search.set("đăng ký");root.update()
    assert panel.items(),"Vietnamese search finds nothing"
    panel.search.set("")
    panel.pick_cat("Mạng xã hội");root.update()
    shot(panel,dst.with_name("Edit-stickers.png"))
    out["stickers"]=len(E.ids())
    panel.pick_cat("Nhãn động");root.update()
    assert len(panel.items())==7
    assert len(panel.inner.winfo_children())==7
    shot(panel,dst.with_name("Edit-motion-stickers.png"))
    n=len(page.p["layers"])
    panel.v_in.set("Không");panel.v_out.set("Không")
    panel.add("motion_pink");root.update()
    assert len(page.p["layers"])==n+1
    apng=page.p["layers"][-1]["path"]
    with Image.open(apng) as im:
        assert im.is_animated and im.n_frames>10
    page.do_undo();root.update()
    assert len(page.p["layers"])==n
    out["motion_stickers"]=7
    # ---- them nhan dan bang bang chon
    n0=len(page.p["layers"]);depth=len(page.undo)
    panel.v_in.set("Phóng to");panel.v_loop.set("Nhịp đập");panel.v_out.set("Thu nhỏ");panel.v_dur.set("2,5")
    panel.add("sub_dangky");root.update()
    assert len(page.p["layers"])==n0+1 and len(page.undo)==depth+1
    rec=page.p["layers"][-1]
    assert rec["kind"]=="image" and rec["anim_in"]=="Phóng to" and rec["anim_loop"]=="Nhịp đập" and rec["anim_out"]=="Thu nhỏ"
    assert abs((rec["end"]-rec["start"])-2.5)<.05 and Path(rec["path"]).is_file()
    assert page.sel==("layers",len(page.p["layers"])-1)
    assert page.fields["anim_in"].get()=="Phóng to" and page.fields["anim_out"].get()=="Thu nhỏ"
    page.do_undo();root.update()
    assert len(page.p["layers"])==n0
    # ---- cum Like -> Dang ky -> Chuong: 3 lop, mot lan hoan tac go het
    depth=len(page.undo)
    panel.combo_subscribe();root.update()
    combo=page.p["layers"][n0:]
    assert len(combo)==3 and all(c["kind"]=="image" for c in combo)
    assert [c["start"] for c in combo]==sorted(c["start"] for c in combo) and combo[0]["start"]<combo[2]["start"]
    assert len(page.undo)==depth+1
    page.do_undo();root.update()
    assert len(page.p["layers"])==n0
    # ---- nhan dan cua toi: chep vao thu muc rieng, hien trong tab "Cua toi"
    mine=d/"Anh-cua-toi.jpg"
    Image.new("RGB",(200,120),"#c33").save(mine)
    old_user=E.user_folder
    E.user_folder=lambda:d/"my-stickers"
    try:
        (d/"my-stickers").mkdir(exist_ok=True)
        E.import_user(str(mine))
        assert not panel.winfo_exists(),"Bang nhan dan phai tu dong dong sau khi them thanh cong (2.5.91)"
        page.open_stickers();root.update()                                   # mo lai bang vua dong de thu muc «Cua toi»
        panel=page._sticker_panel
        assert panel.winfo_exists()
        panel.pick_cat("Của tôi");root.update()
        assert len(panel.items())==1,panel.items()
        panel.add(panel.items()[0][0]);root.update()
        assert page.p["layers"][-1]["path"].endswith(".jpg")
        page.do_undo()
    finally:
        E.user_folder=old_user
    assert not panel.winfo_exists(),"Them nhan dan «Cua toi» xong bang phai dong"
    # ---- hop thoai Xuat video
    saved=edit_export_ui.SETTINGS
    edit_export_ui.SETTINGS=d/"edit_export.json"
    got=[]
    try:
        dlg=edit_export_ui.ExportDialog(page,copy.deepcopy(page.p),page.frame,page.t,lambda dest,o:got.append((dest,o)),default_name="Video thu")
        root.update()
        info0=dlg.info.get();assert "1080" in info0 and "MB" in info0,info0
        dlg.v["res"].set("720P");root.update()
        assert "1280" in dlg.info.get() or "720" in dlg.info.get(),dlg.info.get()
        dlg.v["quality"].set("Tùy chỉnh");dlg.v["custom_mbps"].set("20");root.update()
        assert dlg.custom_entry.winfo_ismapped()
        o=dlg.options();assert o["res"]=="720P" and o["custom_mbps"]==20 and o["fps"]==30
        dlg.v["quality"].set(core_quality(1));root.update()
        assert not dlg.custom_entry.winfo_ismapped()
        dlg.v["fmt"].set("mov");dlg.v["fps"].set("50fps");dlg.flags["cover"].set(True);dlg.flags["srt"].set(True);dlg.flags["mp3"].set(True);root.update()
        shot(dlg,dst.with_name("Edit-export.png"))
        dlg.v["folder"].set(str(d/"xuat"))
        dlg.ok();root.update()
        assert got and got[0][0].name=="Video thu.mov" and got[0][0].parent==d/"xuat",got
        assert got[0][1]["fps"]==50 and got[0][1]["fmt"]=="mov" and got[0][1]["srt"] and got[0][1]["mp3"] and got[0][1]["cover"]
        assert (d/"edit_export.json").is_file()
        # lan sau mo lai: nho cai dat da luu
        dlg2=edit_export_ui.ExportDialog(page,copy.deepcopy(page.p),page.frame,page.t,lambda *a:None)
        assert dlg2.v["res"].get()=="720P" and dlg2.v["fmt"].get()=="mov" and dlg2.v["folder"].get()==str(d/"xuat")
        dlg2.destroy()
    finally:
        edit_export_ui.SETTINGS=saved
    out["export_dialog"]=True
    root.update()
    return out

def edit_fontpick_first(fp):
    import edit_fontpick
    return edit_fontpick.first_row(len(fp.items),fp.hover)

def core_quality(i):
    return ec.QUALITY[i]

if __name__=="__main__":
    main(sys.argv[1])
