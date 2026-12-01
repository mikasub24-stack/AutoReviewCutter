# -*- coding: utf-8 -*-
"""Che do KHONG giao dien:   AutoStudio.exe --hub-install-all [tep_tien_do]
Trinh cai dat (Setup.exe) goi luc cai: tai het cac goi KHUYEN DUNG con thieu (ffmpeg, mo hinh nghe giong / hieu y / hieu hinh, thu vien GPU neu co card NVIDIA,
moi truong + mo hinh giong Ninh Don), de cai xong la mo app dung ngay. Dung chung code cua tab 'Tai du lieu can thiet' (packs.py).

Tep tien do la VAN BAN ASCII MOT DONG (Setup doc bang Pascal nen khong dung JSON / tieng Viet co dau), ghi de khoang 1 giay mot lan:
    TRANG_THAI|phan_nghin|nhip|so_thu_tu|tong_so|khoa_goi|phan_tram|MB
  TRANG_THAI  R dang chay · D xong het · F xong nhung co goi loi (khoa_goi = cac khoa loi, cach nhau dau phay) · C bi huy · E khong du o dia
              (khi E: phan_tram = MB con trong, MB = MB can)
  phan_nghin  0..1000 tien do chung (theo dung luong uoc luong cua tung goi) · nhip: so tang moi lan ghi -> Setup biet tien trinh con SONG
  khoa_goi    khoa goi dang tai (ffmpeg, whisper_medium, embed, clip, cuda, nd_env, nd_model)
Tep huy:  <tep_tien_do>.cancel  (Setup tao khi nguoi dung bam Huy) -> dung nhe, qua 6 giay chua dung thi thoat cung.
Ma thoat: 0 xong · 1 co goi loi · 3 bi huy · 4 khong du o dia.   Nhat ky chi tiet: <du lieu>\\hub\\install.log"""
import os, sys, time, shutil, threading, traceback

from datahub import packs

HEARTBEAT = 1.0
HARD_EXIT_AFTER = 6.0


def hub_dir():
    import tools
    d = os.path.join(tools.DATA, "hub")
    os.makedirs(d, exist_ok=True)
    return d


def default_path():
    return os.path.join(hub_dir(), "install_progress.txt")


class Reporter:
    """Giu trang thai chung va ghi tep tien do (luong nen ghi them nhip moi giay)."""

    def __init__(self, path, log_path=None):
        self.path = path
        self.lock = threading.Lock()
        self.state, self.idx, self.n, self.key, self.pct, self.mb, self.permille, self.tick = "R", 0, 0, "", 0, 0, 0, 0
        self.logf = None
        if log_path:
            try:
                self.logf = open(log_path, "a", encoding="utf-8", buffering=1)
                self.logf.write("\n===== %s =====\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            except OSError:
                self.logf = None
        self.stop_hb = threading.Event()

    def log(self, t):
        if self.logf:
            try:
                self.logf.write("%s %s\n" % (time.strftime("%H:%M:%S"), str(t).rstrip()))
            except Exception:
                pass

    def set(self, **kw):
        with self.lock:
            for k, v in kw.items():
                setattr(self, k, v)
            if "permille" in kw and self.state == "R":
                self.permille = max(0, min(999, int(self.permille)))
        self.write()

    def write(self):
        with self.lock:                                # ghi TRONG khoa: luong nen khong the ghi de dong cu len dong 'xong' cua luong chinh
            self.tick += 1
            clean = lambda s: str(s).replace("|", "/").replace("\r", " ").replace("\n", " ")
            line = "%s|%d|%d|%d|%d|%s|%d|%d\n" % (self.state, self.permille, self.tick, self.idx, self.n, clean(self.key), int(self.pct), int(self.mb))
            tmp = self.path + ".tmp"
            try:
                with open(tmp, "w", encoding="ascii", errors="replace") as f:
                    f.write(line)
                os.replace(tmp, self.path)             # Setup dang doc dung luc do thi lan sau ghi lai (nhip van tang)
            except OSError:
                try:
                    with open(self.path, "w", encoding="ascii", errors="replace") as f:
                        f.write(line)
                except OSError:
                    pass

    def start_heartbeat(self, on_cancel_file):
        cancel_path = self.path + ".cancel"

        def loop():
            while not self.stop_hb.wait(HEARTBEAT):
                if os.path.exists(cancel_path):
                    on_cancel_file()
                    return
                self.write()
        threading.Thread(target=loop, daemon=True).start()

    def close(self):
        self.stop_hb.set()
        if self.logf:
            try:
                self.logf.close()
            except Exception:
                pass


def pick(pack_list):
    """Goi can tai: KHUYEN DUNG + dang thieu (+ mo hinh giong neu dang cai moi truong giong)."""
    st = {}
    for p in pack_list:
        try:
            st[p.key] = p.status()[0]
        except Exception:
            st[p.key] = "na"
    sel = [p for p in pack_list if p.recommended and st[p.key] == "missing"]
    keys = [p.key for p in sel]
    if "nd_env" in keys and st.get("nd_model") == "na":
        sel.append(next(p for p in pack_list if p.key == "nd_model"))
    return sel


def free_mb(path=None):
    try:
        return shutil.disk_usage(path or os.path.expanduser("~")).free / 1048576.0
    except Exception:
        return 0.0


def run(path, pack_list=None, retries=1, retry_wait=3.0, hard_exit=None, disk_path=None, log_path=None):
    """Chay het; tra ve ma thoat (xem dau tep). hard_exit(code): ham thoat cung khi huy ma tien trinh khong dung kip (mac dinh os._exit)."""
    hard_exit = hard_exit or os._exit
    pack_list = pack_list if pack_list is not None else packs.make_packs()
    rep = Reporter(path, log_path)
    cur = {"ctx": None, "cancel": False}
    finished = threading.Event()

    def on_cancel_file():
        cur["cancel"] = True
        rep.log("Nguoi dung bam Huy")
        c = cur["ctx"]
        if c is not None:
            c.stop()
        if not finished.wait(HARD_EXIT_AFTER):
            rep.set(state="C")
            rep.close()
            hard_exit(3)
    try:
        sel = pick(pack_list)
        rep.n = len(sel)
        rep.log("Can tai: %s" % ", ".join(p.key for p in sel))
        if not sel:
            rep.set(state="D", permille=1000)
            return 0
        total = float(sum(max(1, p.mb) for p in sel))
        need, free = total, free_mb(disk_path)
        if free and free < need * 1.1:
            rep.log("Khong du o dia: can ~%d MB, con %d MB" % (need, free))
            rep.set(state="E", pct=free, mb=need)
            return 4
        rep.set(state="R", permille=0)
        rep.start_heartbeat(on_cancel_file)
        done_mb, failed, skipped = 0.0, [], set()
        for i, pk in enumerate(sel):
            if cur["cancel"]:
                break
            if pk.key == "nd_model" and "nd_env" in failed:
                rep.log("Bo qua nd_model vi nd_env loi")
                continue
            rep.set(idx=i + 1, key=pk.key, pct=0, mb=0)
            weight = float(max(1, pk.mb))

            def prog(pct, text="", pk=pk, base=done_mb, weight=weight):
                pct = max(0.0, min(100.0, float(pct)))
                p = max(rep.permille, int((base + pct / 100.0 * weight) / total * 1000))
                rep.set(pct=pct, mb=int(pct / 100.0 * weight), permille=p)
            ctx = packs.Ctx(progress=prog, log=rep.log)
            cur["ctx"] = ctx
            ok = False
            for attempt in range(retries + 1):
                try:
                    rep.log("Tai %s (lan %d)" % (pk.key, attempt + 1))
                    pk.install(ctx)
                    if pk.status()[0] == "missing":
                        raise packs.PackError("Tai xong nhung chua xac nhan duoc (%s)." % pk.status()[1])
                    ok = True
                    break
                except packs.Stopped:
                    cur["cancel"] = True
                    break
                except packs.PackError as e:
                    rep.log("LOI %s: %s" % (pk.key, e))
                except Exception:
                    rep.log("LOI %s:\n%s" % (pk.key, traceback.format_exc()[-1500:]))
                if attempt < retries and not ctx.cancelled():
                    t0 = time.time()
                    while time.time() - t0 < retry_wait and not cur["cancel"]:
                        time.sleep(0.2)
                if cur["cancel"]:
                    break
            if cur["cancel"]:
                break
            if not ok:
                failed.append(pk.key)
            done_mb += weight
            rep.set(permille=int(done_mb / total * 1000))
        cur["ctx"] = None
        if cur["cancel"]:
            rep.set(state="C")
            return 3
        if failed:
            rep.set(state="F", key=",".join(failed), permille=1000)
            return 1
        rep.set(state="D", permille=1000)
        return 0
    except BaseException:
        rep.log("LOI khong mong doi:\n" + traceback.format_exc()[-1500:])
        rep.set(state="F", key="loi", permille=max(rep.permille, 0))
        return 1
    finally:
        finished.set()
        rep.close()


def main(argv):
    i = argv.index("--hub-install-all")
    path = argv[i + 1] if len(argv) > i + 1 and not argv[i + 1].startswith("--") else default_path()
    for f in (path, path + ".cancel", path + ".tmp"):
        try:
            os.remove(f)
        except OSError:
            pass
    return run(path, log_path=os.path.join(hub_dir(), "install.log"))


if __name__ == "__main__":
    sys.exit(main(sys.argv))
