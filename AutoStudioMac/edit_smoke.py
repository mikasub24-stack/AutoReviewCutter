"""Render the actual Tk Editor page with synthetic assets and capture its window."""
import json,sys,tempfile,time,tkinter as tk
from pathlib import Path
from types import SimpleNamespace
from PIL import Image,ImageDraw,ImageFont,ImageGrab
import edit_tab
import edit_render as ec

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
        assert {"Bangers","Be Vietnam Pro","Anton","Montserrat"}<=set(installed),installed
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
        root.title("Auto Studio Edit Preview 2.5.67  |  Bản dựng mẫu")
        W=max(910,min(1420,root.winfo_screenwidth()-36))
        H=max(560,min(820,root.winfo_screenheight()-107))
        root.geometry(f"{W}x{H}+15+15");root.configure(bg=edit_tab.BG)
        page=edit_tab.Page(root,SimpleNamespace());page.pack(fill="both",expand=True)
        page.p["clips"]=[dict(path=str(img),**{"in":0.,"out":11.},max=3600.,audio=False),
                         dict(path=str(img),**{"in":0.,"out":7.},max=3600.,audio=False)]
        page.p["audio"]=[dict(kind="audio",path=str(d/"Giong-doc-TTS.wav"),start=.2,end=17.6,raw=17.4,gain=1,speed=1,pitch=False)]
        page.p["layers"]=[
            dict(kind="image",path=str(lp),start=0,end=18,x=.89,y=.18,w=.15,h=.17),
            dict(kind="blur",start=0,end=12,x=.5,y=.78,w=.39,h=.12,strength=21),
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
        root.update_idletasks();root.lift();root.update()
        page.zoom_timeline(1.35)
        assert page.tzoom>1
        page.reset_timeline();root.update()
        assert len(page.tiles)==12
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
        assert page.timeline.winfo_height()>=130, page.timeline.winfo_height()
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
        dst.with_suffix(dst.suffix+".ok").write_text(json.dumps({"media":7,"duration":18,"fonts":list(installed),"presets":12,"side_split":True,"timeline_split":True,"window":[W,H]},ensure_ascii=False),encoding="utf-8")
        root.destroy()

if __name__=="__main__":
    main(sys.argv[1])
