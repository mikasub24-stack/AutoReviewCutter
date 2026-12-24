"""Doc khung hinh khi PHAT bang MOT tien trinh ffmpeg chay lien tuc (khong goi ffmpeg rieng cho tung khung).

Vi sao: truoc day moi khung xem la mot lenh `ffmpeg -ss … -i video` rieng: mo tep + tim vi tri + giai ma + tat (~60 ms tren tep 1 gio,
tep 11 gio con lau hon vi phai doc bang chi muc cua ca tep) -> chi ~10 khung / giay va ton CPU, nhin la giat. Nay khi phat:
  * moi doan clip (cat / toc do / lat) mo MOT tien trinh doc lien tuc tu vach phat, ra khung tho RGB dung kich thuoc khung xem;
  * ong dan day thi ffmpeg tu cho (chi doc truoc AHEAD khung so voi vach phat) -> khong an RAM / CPU thua;
  * clip ke tiep duoc mo san LEAD giay truoc khi toi (chuyen clip khong khung dung hinh).
Hinh luon theo vach phat (dong ho thoi gian, cung dong ho voi tieng), khong phai nguoc lai: ffmpeg cham thi bo khung, khong keo vach phat.
Khong import tkinter."""
import collections
import subprocess
import threading
import time

import edit_render as R

FPS = 24            # khung / giay cua luong xem (theo thoi gian ban dung, da tinh toc do clip)
AHEAD = 6           # doc truoc toi da bay nhieu khung so voi vach phat
LEAD = 2.           # mo san clip ke tiep khi con chung nay giay
JUMP = .6           # vach phat nhay hon chung nay giay giua hai nhip dong ho = nguoi dung tua / keo (khong phai phat tu nhien)
STALL = 8.          # mo xong chung nay giay ma chua ra khung nao = coi nhu hong


def stream_args(path, pos, remain, w, h, speed=1., flip="", fps=FPS):
    """Doi so ffmpeg: doc `remain` giay nguon tu `pos`, ra khung RGB tho w x h (phan thua quanh khung tu to den, giong cach khung xem tu can giua)."""
    vf = []
    if "h" in flip:
        vf.append("hflip")
    if "v" in flip:
        vf.append("vflip")
    if abs(speed - 1) >= .0005:
        vf.append(f"setpts=(PTS-STARTPTS)/{speed:.6f}")
    vf += [f"fps={fps}", f"scale={w}:{h}:force_original_aspect_ratio=decrease", f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black", "format=rgb24"]
    return ["-v", "error", "-nostdin", "-ss", f"{max(0., pos):.3f}", "-t", f"{max(.05, remain):.3f}", "-i", str(path), "-an", "-sn", "-dn",
            "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]


def _spawn(ff, args):
    return subprocess.Popen([ff, *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=R.NOWIN)


class FrameStream:
    """Mot tien trinh ffmpeg doc lien tuc mot doan clip. `t0` = thoi diem tren ban dung ung voi khung dau (khung i ung voi t0 + i / fps)."""

    def __init__(self, ff, path, pos, remain, w, h, speed, flip, t0, fps=FPS, spawn=None):
        self.key = (str(path), round(pos, 3), round(remain, 3), round(speed, 6), flip, w, h)
        self.t0 = t0
        self.fps = fps
        self.w, self.h = w, h
        self.size = w * h * 3
        self.span = remain / max(.01, speed)             # do dai doan nay tren ban dung
        self.frames = collections.deque()
        self.cv = threading.Condition()
        self.want = 0
        self.count = 0
        self.head = -1                                   # chi so khung moi nhat da doc
        self.opened = time.monotonic()
        self.dead = False
        self.stopped = False
        src = path
        if spawn is None:
            try:
                import lowmem
                src = lowmem.preview_path(ff, path)              # may nhe + video 2K / 4K: phat tu ban xem nhe 540p
            except Exception:
                src = path
        self.proc = (spawn or _spawn)(ff, stream_args(src, pos, remain, w, h, speed, flip, fps))
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        idx = 0
        try:
            while not self.stopped:
                with self.cv:
                    while not self.stopped and idx > self.want + AHEAD:        # vach phat chua toi: ffmpeg cho (ong dan day)
                        self.cv.wait(.2)
                if self.stopped:
                    break
                buf = self.proc.stdout.read(self.size)
                if len(buf) < self.size:
                    break
                with self.cv:
                    self.frames.append((idx, buf))
                    self.count += 1
                    self.head = idx
                idx += 1
        except (OSError, ValueError):
            pass
        finally:
            self.dead = True
            self._kill()

    def _kill(self):
        try:
            self.proc.kill()
        except Exception:
            pass
        try:
            self.proc.stdout.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=3)
        except Exception:
            pass

    def covers(self, t):
        return self.t0 - .05 <= t <= self.t0 + self.span + .1

    def frame_at(self, t):
        """(chi so khung, byte RGB) moi nhat khong sau thoi diem `t`; None neu chua co khung nao."""
        want = max(0, int((t - self.t0) * self.fps + 1e-6))
        with self.cv:
            self.want = want
            self.cv.notify_all()
            best = None
            for item in self.frames:
                if item[0] <= want:
                    best = item
                else:
                    break
            while self.frames and best is not None and self.frames[0][0] < best[0]:
                self.frames.popleft()                                          # khung cu hon khung dang hien khong dung toi nua
            return best

    def has(self, t):
        """Khung cua thoi diem `t` da co san (da doc toi do va chua bi bo)."""
        want = max(0, int((t - self.t0) * self.fps + 1e-6))
        with self.cv:
            return bool(self.frames) and self.frames[0][0] <= want <= self.head

    @property
    def failed(self):
        """Khong doc duoc: da ket thuc ma chua ra khung nao (tep hong / ffmpeg khong chay), hoac mo qua STALL giay van chua co khung."""
        return self.count == 0 and (self.dead or time.monotonic() - self.opened > STALL)

    def stop(self):
        self.stopped = True
        with self.cv:
            self.cv.notify_all()
        try:
            self.proc.kill()                                                   # dung ngay, khong doi luong doc (no se tu dong tien trinh)
        except Exception:
            pass


class StreamPlayer:
    """Giu luong cua clip dang phat + luong mo san cua clip ke tiep. `segments(i)` tra (path, pos_nguon_dau, so_giay_nguon, toc_do, flip, t_dau_tren_ban_dung)."""

    def __init__(self, ff, spawn=None):
        self.ff = ff
        self.spawn = spawn
        self.cur = None
        self.nxt = None
        self.last_t = None

    def _open(self, seg, w, h, t0):
        path, pos, remain, speed, flip, _start = seg
        return FrameStream(self.ff, path, pos, remain, w, h, speed, flip, t0, spawn=self.spawn)

    def frame(self, t, w, h, now, after=None):
        """Khung cua thoi diem `t`. `now` = (path, pos_nguon_tai_t, so_giay_nguon_con_lai, toc_do, flip, t_dau_clip); `after` = cung dang do cho clip ke
        (pos = dau clip) hoac None. Tra (chi so, byte) | None | 'failed' (luong khong doc duoc: dung cach cu)."""
        cur = self.cur
        jumped = self.last_t is not None and abs(t - self.last_t) > JUMP
        self.last_t = t
        want_key = (str(now[0]), round(now[1], 3), round(now[2], 3), round(now[3], 6), now[4], w, h)
        if cur is not None and (cur.w, cur.h) == (w, h) and not cur.stopped and cur.key[0] == want_key[0] and cur.key[3:] == want_key[3:] and cur.covers(t) \
                and not (jumped and not cur.has(t)):
            pass                                                              # luong dang chay van dung (cung doan, vach phat nam trong no)
        else:
            if self.nxt is not None and self.nxt.t0 - .05 <= t <= self.nxt.t0 + self.nxt.span and self.nxt.key[0] == want_key[0] \
                    and self.nxt.key[3:] == want_key[3:] and (self.nxt.w, self.nxt.h) == (w, h) and abs(self.nxt.key[1] - now[1]) < .5 + max(0., t - self.nxt.t0) * now[3]:
                self._drop(cur)
                cur, self.cur, self.nxt = self.nxt, self.nxt, None           # den clip ke tiep: dung luong da mo san
            else:
                self._drop(cur)
                self.cur = cur = self._open(now, w, h, t)
        if after is not None and (self.nxt is None or self.nxt.stopped or self.nxt.key[0] != str(after[0]) or self.nxt.key[1] != round(after[1], 3)
                                  or (self.nxt.w, self.nxt.h) != (w, h)):
            if after[5] - t <= LEAD:                                          # con it giay moi mo san (khong mo ca chuoi clip)
                self._drop(self.nxt)
                self.nxt = self._open(after, w, h, after[5])
        if cur.failed:
            return "failed"
        return cur.frame_at(t)

    @staticmethod
    def _drop(s):
        if s is not None:
            s.stop()

    def stop(self):
        self._drop(self.cur)
        self._drop(self.nxt)
        self.cur = self.nxt = None
