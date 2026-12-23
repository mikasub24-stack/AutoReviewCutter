# -*- coding: utf-8 -*-
"""Thử ✨ Tự dựng với AI nghe giọng THẬT (faster-whisper) trên Windows (GitHub Actions), không giả lập.

1. Tạo giọng đọc tiếng Việt thật bằng edge-tts (biết trước lời đọc).
2. Tạo 3 video gốc 16:9.
3. Chạy đúng đường của app: `python app.py --tu-dung-task vào.json ra.json` (tiến trình riêng, như khi bấm nút).
4. So chữ AI nghe được (phụ đề) với lời đọc: tỉ lệ từ khớp phải >= NGUONG.
5. Xuất MP4 bằng edit_render rồi check_output.
Kết quả, phụ đề, file log để trong thư mục ra (tham số 1)."""
import os, sys, json, time, shutil, subprocess, asyncio, difflib, re, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
NGUONG = .80
LOI = ("Năm 1965, tại thung lũng Ia Drang, một tiểu đoàn lính Mỹ đổ bộ bằng trực thăng. "
       "Họ không biết rằng cả một trung đoàn đang chờ sẵn trong rừng. "
       "Trận đánh kéo dài ba ngày ba đêm! Hơn hai trăm người đã không bao giờ trở về. "
       "Đây là câu chuyện có thật, được kể lại từ những người sống sót.")
GIONG = "vi-VN-HoaiMyNeural"
NGUON = ("Đây là thung lũng Ia Drang. Những chiếc trực thăng hạ xuống bãi đáp giữa rừng, binh lính nhảy xuống và tỏa ra xung quanh. Không ai biết đối phương đang ở rất gần.",
         "Trận đánh kéo dài ba ngày. Tiếng súng vang khắp thung lũng, khói bốc lên từ những đám cỏ khô. Nhiều người đã ngã xuống và không bao giờ trở về.",
         "Nhiều năm sau, những người sống sót quay lại nơi này. Họ kể lại câu chuyện có thật về những ngày khốc liệt ấy cho thế hệ sau.")


def norm_words(t):
    t = unicodedata.normalize("NFC", str(t)).lower()
    t = re.sub(r"[^\w\s]", " ", t)
    return t.split()


def windows_now():
    """(số cửa sổ console đang hiện, số cửa sổ Auto Studio / Tk đang hiện) — chỉ Windows."""
    if os.name != "nt":
        return 0, 0
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    out = [0, 0]
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        if u.IsWindowVisible(h):
            buf = ctypes.create_unicode_buffer(256)
            u.GetClassNameW(h, buf, 256)
            cls = buf.value
            if cls in ("ConsoleWindowClass", "CASCADIA_HOSTING_WINDOW_CLASS"):
                out[0] += 1
            elif cls == "TkTopLevel":
                out[1] += 1
        return True
    u.EnumWindows(proto(cb), 0)
    return out[0], out[1]


def run_watch(cmd, jout, stop_at=None, timeout=3000):
    """Chạy tiến trình tính GIỐNG APP (CREATE_NO_WINDOW, không console), đếm cửa sổ console / app bật thêm trong lúc chạy."""
    base = windows_now()
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {"start_new_session": True}
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
    seen = {"console": 0, "app": 0, "last": ""}
    t0 = time.time()
    while p.poll() is None and time.time() - t0 < timeout:
        c, a = windows_now()
        seen["console"] = max(seen["console"], c - base[0])
        seen["app"] = max(seen["app"], a - base[1])
        try:
            seen["last"] = open(jout + ".prog", encoding="utf-8").read().strip()
        except Exception:
            pass
        if stop_at and stop_at in seen["last"]:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=0x08000000)
            else:
                import signal
                os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            print("đã dừng lần 1 ở:", seen["last"], flush=True)
            return seen, p.returncode
        time.sleep(.2)
    if p.poll() is None:
        p.kill()
    return seen, p.returncode


def main(out_dir):
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")       # Windows: bảng mã cp1252 không in được tiếng Việt
        except Exception:
            pass
    os.makedirs(out_dir, exist_ok=True)
    import tools, edit_render as core, edit_autoedit as AE
    ff = tools.find_ffmpeg() or shutil.which("ffmpeg")
    assert ff, "không có ffmpeg"
    rep = dict(ok=False)
    t0 = time.time()

    voice = os.path.join(out_dir, "giong.mp3")
    if os.environ.get("TUDUNG_CHECK_VOICE"):                     # chạy thử ở máy không có mạng tới Microsoft
        shutil.copy(os.environ["TUDUNG_CHECK_VOICE"], voice)
    else:
        import edge_tts
        asyncio.run(edge_tts.Communicate(LOI, GIONG).save(voice))
    vd = core.probe(ff, voice)["dur"]
    rep["giong_giay"] = round(vd, 2)
    print("giọng:", vd, "giây", flush=True)

    vids = []
    for i, src in enumerate(("testsrc2=s=1280x720:r=30", "mandelbrot=s=1280x720:r=30", "life=s=1280x720:r=30:mold=10:ratio=.4:death_color=#202020:life_color=#40c060")):
        p = os.path.join(out_dir, "goc_%d.mp4" % i)
        sa = os.path.join(out_dir, "goc_%d.mp3" % i)                 # video gốc có tiếng nói thật (lời gốc cùng ý với giọng TTS)
        if os.environ.get("TUDUNG_CHECK_VOICE"):
            shutil.copy(os.environ["TUDUNG_CHECK_VOICE"], sa)
        else:
            import edge_tts
            asyncio.run(edge_tts.Communicate(NGUON[i], "vi-VN-NamMinhNeural").save(sa))
        subprocess.run([ff, "-v", "error", "-y", "-f", "lavfi", "-i", src, "-i", sa, "-filter_complex", "[1:a]apad[a]", "-map", "0:v", "-map", "[a]",
                        "-t", "40", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", p], check=True)
        vids.append(p)
    voices = [dict(kind="audio", path=voice, start=0., end=vd, raw=vd, gain=1., speed=1., pitch=False, role="voice", label="giong.mp3")]
    opts = dict(frame="1920 × 1080", frame_key="1920 × 1080", pace="fast", motion="off", subs=True, bgm=True, bgm_vol=.1, show=False,
                fit="fill", trans="on", speed="on", karaoke=True, duck=True, judge=True, color="on")
    job = dict(ff=ff, model="auto", voices=voices, vids=vids, opts=opts, safe=False)
    jin, jout = os.path.join(out_dir, "vao.json"), os.path.join(out_dir, "ra.json")
    json.dump(job, open(jin, "w", encoding="utf-8"), ensure_ascii=False)
    cmd = [sys.executable, os.path.join(HERE, "app.py"), "--tu-dung-task", jin, jout]
    # LẦN 1: chạy như app (tiến trình không có console), dừng giữa chừng khi đã sang video 2/3
    t1 = time.time()
    seen1, _ = run_watch(cmd, jout, stop_at="Video 2/")
    rep["lan1_giay"] = round(time.time() - t1, 1)
    rep["lan1_dung_o"] = seen1["last"]
    rep["cua_so_console_lan1"] = seen1["console"]
    rep["cua_so_app_lan1"] = seen1["app"]
    # LẦN 2: chạy lại -> phải dùng lại phần đã nghe / phân tích của video 1 (và giọng)
    for f in (jout, jout + ".prog", jout + ".part"):
        try:
            os.remove(f)
        except OSError:
            pass
    t1 = time.time()
    seen2, rc = run_watch(cmd, jout)
    rep["tien_trinh_ma_thoat"] = rc
    rep["giay_phan_tich"] = round(time.time() - t1, 1)
    rep["cua_so_console_lan2"] = seen2["console"]
    rep["cua_so_app_lan2"] = seen2["app"]
    try:
        shutil.copy(AE.log_path(), os.path.join(out_dir, "tu_dung_log.txt"))
    except Exception as e:
        print("không chép được log:", e)
    assert os.path.exists(jout), "tiến trình tính không ghi kết quả (mã %s)" % r.returncode
    got = json.load(open(jout, encoding="utf-8"))
    assert got.get("plan"), "lỗi: %s" % got.get("error")
    plan, info = got["plan"], got["rep"]
    caps = [o for o in plan["layers"] if o["kind"] == "text"]
    heard = " ".join(o["text"] for o in caps)
    open(os.path.join(out_dir, "phu_de.txt"), "w", encoding="utf-8").write(
        "\n".join("%6.2f-%6.2f  %s" % (o["start"], o["end"], o["text"]) for o in caps))
    a, b = norm_words(LOI), norm_words(heard)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    hit = sum(m.size for m in sm.get_matching_blocks())
    rep.update(canh=info["clips"], phu_de=len(caps), tu_loi=len(a), tu_nghe=len(b), tu_khop=hit, ti_le_khop=round(hit / len(a), 3),
               nghe_duoc=heard, che_do_an_toan=info.get("safe"), tong_giay=round(info["total"], 2))
    print("AI nghe được:", heard, flush=True)
    print("khớp %d/%d từ = %.1f%%" % (hit, len(a), 100 * hit / len(a)), flush=True)

    mp4 = os.path.join(out_dir, "ket_qua.mp4")
    p = dict(fps=30, **plan)
    t2 = time.time()
    core.render(ff, core.visible_project(p), mp4, False, lambda s: None, None, {})
    rep["giay_xuat"] = round(time.time() - t2, 1)
    try:                                                            # thời gian từng lần nghe (giọng TTS / tiếng gốc từng video) trong nhật ký
        rep["nghe"] = [ln.split(" ", 2)[2].strip() for ln in open(os.path.join(out_dir, "tu_dung_log.txt"), encoding="utf-8") if "Nghe " in ln and "giây" in ln and "bằng '" in ln][-8:]
    except Exception:
        pass
    probs = core.check_output(ff, p, mp4, {})
    rep["loi_ban_xuat"] = probs
    rep["giay_tong"] = round(time.time() - t0, 1)
    log_txt = open(os.path.join(out_dir, "tu_dung_log.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(out_dir, "tu_dung_log.txt")) else ""
    lan2 = log_txt[log_txt.rfind("--- tiến trình tính"):]
    import re as _re
    nghe2 = {m.group(1): float(m.group(2)) for m in _re.finditer(r"Nghe (\S+) bằng '[^']+': ([\d.]+) giây", lan2)}
    rep["nghe_lan2"] = nghe2
    rep["dung_lai_video1"] = nghe2.get("goc_0.mp4", 99.) < 1. and nghe2.get("giong.mp3", 99.) < 1.
    rep["ok"] = (not probs and hit / len(a) >= NGUONG and abs(info["total"] - vd) < 1. and rep["dung_lai_video1"]
                 and rep["cua_so_console_lan1"] == 0 and rep["cua_so_console_lan2"] == 0 and rep["cua_so_app_lan1"] == 0 and rep["cua_so_app_lan2"] == 0)
    json.dump(rep, open(os.path.join(out_dir, "bao_cao.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1), flush=True)
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "tudung_asr_out")))
