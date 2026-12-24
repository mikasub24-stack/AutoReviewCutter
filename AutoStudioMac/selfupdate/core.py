# -*- coding: utf-8 -*-
"""TU CAP NHAT Auto Studio (khong giao dien; giao dien o tab.py).

Cach hoat dong:
  1) Ban dat 2 tep len CUNG MOT cho tren mang: AutoStudio_v<ban>.zip (hoac Setup.exe) va update.json (build.bat tu sinh trong dist\\ - xem make_update.py).
  2) Dat dia chi cua update.json vao appinfo.UPDATE_URL (1 dong, roi build). Chuong trinh dang chay hoi dia chi do: co ban moi hon -> bao nguoi dung.
  3) Nguoi dung dong y: tai tep (tiep tuc duoc neu dut mang) -> kiem tra ma sha256 ->
       - .zip (MAC DINH): GIAI NEN vao thu muc RIENG canh ban dang chay (<cha>\\AutoStudio_v<ban>), KHONG cai de, KHONG chep ban cu. Dong chuong trinh, mo ban moi.
         Ban moi, luc khoi dong, lam not: (a) tro lai cac loi tat Desktop / Start Menu dang tro vao ban cu, (b) neu nguoi dung tich "Xoa ban cu" thi xoa thu muc ban cu.
         Khong tich thi ban cu con nguyen de quay lai (mo AutoStudio.exe trong thu muc cua no).
       - .exe : chay Setup.exe che do /SILENT (cai de len ban cu, tu mo lai). Dung neu ban chi muon phat hanh bang Setup.
Du lieu nguoi dung (cai dat, mo hinh AI da tai, ffmpeg...) nam o ~/AutoStudioData va ~/SmartCutData, DUNG CHUNG cho moi ban, nen ban moi khong tai lai.

update.json:  {"version": "2.0.1", "url": "AutoStudio_v2.0.1.zip", "sha256": "...", "size": 123456, "notes": ["...", "..."], "date": "2026-10-14"}
  "url" co the la duong dan TUONG DOI (so voi dia chi update.json, sau khi theo chuyen huong) hoac day du https://...  Duoi tep: .zip hoac .exe (Setup).
Gioi han: ai kiem soat noi dat 2 tep nay thi kiem soat duoc ban cap nhat -> bao ve tai khoan noi dat tep. Chi chap nhan https (tru may cuc bo khi thu)."""
import os, re, sys, json, time, shutil, hashlib, zipfile, subprocess
from urllib.parse import urljoin, urlparse

import appinfo, tools

UPD_DIR = os.path.join(tools.DATA, "update")
NOWIN = 0x08000000 if os.name == "nt" else 0


class UpdateError(RuntimeError):
    pass


class Stopped(RuntimeError):
    pass


def exe_name():
    return appinfo.SLUG + (".exe" if os.name == "nt" else "")


def parse_ver(v):
    nums = re.findall(r"\d+", str(v))
    if not nums:
        raise UpdateError("Số phiên bản không hợp lệ: %r" % (v,))
    return tuple(int(x) for x in nums[:4])


def url_of(cfg=None):
    """Dia chi update.json: cai dat nguoi dung (neu co) > appinfo.UPDATE_URL."""
    u = ((cfg or {}).get("update_url") or "").strip() or (getattr(appinfo, "UPDATE_URL", "") or "").strip()
    return u


def _ok_scheme(u):
    p = urlparse(u)
    return p.scheme == "https" or (p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost"))


def update_message(version, url, sha256, size):
    """Noi dung duoc KY cua update.json: ten phan mem + version + url (nguyen van trong tep) + sha256 + size. Tac gia ky bang private.key (ky_update.py)."""
    return ("%s-update-v1|%s|%s|%s|%d" % (appinfo.SLUG, version, url, sha256, size)).encode("utf-8")


def verify_manifest_sig(d, version, raw_url, sha, size):
    """Kiem chu ky Ed25519 cua update.json bang KHOA CONG KHAI cua phan mem (cung khoa voi key ban quyen). Sai / thieu -> UpdateError.
    Co chu ky thi ai chiem duoc cho dat tep (R2, GitHub...) cung khong day duoc ban gia: app tu choi ban khong co chu ky dung cua tac gia."""
    if not getattr(appinfo, "UPDATE_REQUIRE_SIG", True):
        return
    sig = str(d.get("sig") or "").strip().lower()
    if not sig:
        raise UpdateError("update.json chưa được ký (thiếu chữ ký của tác giả) nên không dùng để cập nhật.")
    if not re.fullmatch(r"[0-9a-f]{128}", sig):
        raise UpdateError("update.json: chữ ký không đúng định dạng.")
    import ed25519, licensing
    if not ed25519.verify(licensing.PUBLIC_KEY, update_message(version, raw_url, sha, size), bytes.fromhex(sig)):
        raise UpdateError("Chữ ký của update.json KHÔNG đúng — tệp có thể bị sửa hoặc không phải của tác giả. Không cập nhật.")


def fetch_manifest(url, timeout=12):
    """Doc + kiem tra update.json. Tra ve dict(version, url (tuyet doi), sha256, size, notes, date). Nem UpdateError."""
    import requests
    if not url:
        raise UpdateError("Chưa đặt địa chỉ cập nhật.")
    if not _ok_scheme(url):
        raise UpdateError("Địa chỉ cập nhật phải bắt đầu bằng https://")
    try:
        r = requests.get(url, timeout=timeout, params={"_": str(int(time.time()))},        # tham so gia + no-cache: khong nhan ban update.json cu nam trong bo nho dem (CDN / proxy)
                         headers={"User-Agent": "AutoStudio-Updater", "Cache-Control": "no-cache"}, allow_redirects=True)
    except Exception as e:
        raise UpdateError("Không kết nối được máy chủ cập nhật (%s)." % str(e)[:120])
    if r.status_code != 200:
        raise UpdateError("Máy chủ cập nhật trả lỗi HTTP %d." % r.status_code)
    try:
        d = r.json()
        parse_ver(d["version"])
        raw_url = str(d["url"]).strip()
        zurl = urljoin(r.url, raw_url)
        sha = str(d["sha256"]).strip().lower()
    except UpdateError:
        raise
    except Exception:
        raise UpdateError("Tệp update.json không đúng định dạng (cần version, url, sha256).")
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise UpdateError("update.json: sha256 không hợp lệ.")
    try:
        size_signed = int(d.get("size") or 0)
    except (TypeError, ValueError):
        raise UpdateError("update.json: size không hợp lệ.")
    verify_manifest_sig(d, str(d["version"]).strip(), raw_url, sha, size_signed)
    if not _ok_scheme(zurl):
        raise UpdateError("Địa chỉ tệp cập nhật phải bắt đầu bằng https://")
    if not urlparse(zurl).path.lower().endswith((".exe", ".zip")):
        raise UpdateError("update.json: tệp cập nhật phải là .exe (trình cài đặt) hoặc .zip.")
    notes = d.get("notes") or []
    if isinstance(notes, str):
        notes = [notes]
    try:
        size = int(d.get("size") or 0)
    except (TypeError, ValueError):
        size = 0
    return dict(version=str(d["version"]).strip(), url=zurl, sha256=sha, size=size, notes=[str(x) for x in notes], date=str(d.get("date") or ""))


def is_newer(m, current=None):
    return parse_ver(m["version"]) > parse_ver(current or appinfo.VERSION)


def check(cfg=None, timeout=12):
    """-> (trang thai, manifest | None, thong bao).  trang thai: 'none' (chua dat dia chi) | 'new' | 'uptodate' | 'error'."""
    url = url_of(cfg)
    if not url:
        return "none", None, "Chưa đặt địa chỉ cập nhật."
    try:
        m = fetch_manifest(url, timeout)
    except UpdateError as e:
        return "error", None, str(e)
    if is_newer(m):
        return "new", m, "Có bản mới %s." % m["version"]
    return "uptodate", m, "Bạn đang dùng bản mới nhất (%s)." % appinfo.VERSION


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def kind_of(m):
    """'setup' (Setup.exe cua Inno) | 'zip' (cac tep chuong trinh nen)."""
    return "setup" if urlparse(m["url"]).path.lower().endswith(".exe") else "zip"


def download(m, progress=None, cancel=None):
    """Tai tep ban moi (.exe hoac .zip; tiep tuc duoc), kiem tra sha256. progress(done, total). Tra ve duong dan tep. Nem UpdateError / Stopped."""
    os.makedirs(UPD_DIR, exist_ok=True)
    final = os.path.join(UPD_DIR, "update_%s.%s" % (m["version"], "exe" if kind_of(m) == "setup" else "zip"))
    part = final + ".part"
    if os.path.isfile(final) and _sha256(final) == m["sha256"]:
        return final
    try:
        tools.download(m["url"], part, progress, cancel, min_size=1_000_000, timeout=(20, 60))
    except tools.Stopped:
        raise Stopped("Đã dừng (phần đã tải được giữ lại để tải tiếp).")
    except tools.ToolError as e:
        raise UpdateError(str(e))
    if _sha256(part) != m["sha256"]:
        try:
            os.remove(part)
        except OSError:
            pass
        raise UpdateError("Tệp cập nhật tải về bị lỗi (sai mã kiểm tra sha256). Bấm tải lại.")
    os.replace(part, final)
    return final


def sibling_dir(version, app_dir=None):
    """Thu muc rieng cua ban moi: canh thu muc ban dang chay, ten  AutoStudio_v<ban>."""
    app_dir = os.path.abspath(app_dir or appinfo.APP_DIR)
    return os.path.join(os.path.dirname(app_dir), "%s_v%s" % (appinfo.SLUG, version))


def stage(zip_path, version, app_dir=None, keep_zip=False):
    """Giai nen zip vao thu muc RIENG canh ban dang chay; tra ve thu muc do (chua AutoStudio.exe). Xoa zip sau khi giai nen xong. Nem UpdateError."""
    dest = sibling_dir(version, app_dir)
    parent = os.path.dirname(dest)
    if not can_write(parent):
        raise UpdateError("Không có quyền ghi vào thư mục:\n%s\n\nHãy chuyển chương trình sang chỗ khác (vd. Desktop / ổ D) hoặc cài lại bằng Setup, rồi cập nhật lại." % parent)
    try:
        need = os.path.getsize(zip_path) * 2.5 + 200 * 1048576
        free = shutil.disk_usage(parent).free
    except OSError:
        need = free = 0
    if free and free < need:
        raise UpdateError("Ổ đĩa không đủ chỗ để giải nén bản mới: cần khoảng %d MB, còn %d MB." % (need / 1048576, free / 1048576))
    tmp = dest + ".part"
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        os.makedirs(tmp)
        with zipfile.ZipFile(zip_path) as z:
            base = os.path.realpath(tmp)
            for n in z.namelist():
                tgt = os.path.realpath(os.path.join(tmp, n))
                if not (tgt == base or tgt.startswith(base + os.sep)):
                    raise UpdateError("Tệp cập nhật chứa đường dẫn không an toàn (%s)." % n)
            z.extractall(tmp)
    except zipfile.BadZipFile:
        shutil.rmtree(tmp, ignore_errors=True)
        raise UpdateError("Tệp cập nhật không phải zip hợp lệ.")
    except OSError as e:
        shutil.rmtree(tmp, ignore_errors=True)
        raise UpdateError("Không giải nén được bản cập nhật (%s) — ổ đĩa đầy?" % e)
    except UpdateError:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    exe = exe_name()
    root = None
    if os.path.isfile(os.path.join(tmp, exe)):
        root = tmp
    else:
        for d in sorted(os.listdir(tmp)):
            if os.path.isfile(os.path.join(tmp, d, exe)):
                root = os.path.join(tmp, d)
                break
    if root is None:
        shutil.rmtree(tmp, ignore_errors=True)
        raise UpdateError("Bản cập nhật không có %s — không phải bản Auto Studio." % exe)
    if os.path.exists(dest):
        shutil.rmtree(dest, ignore_errors=True)
        if os.path.exists(dest):
            shutil.rmtree(tmp, ignore_errors=True)
            raise UpdateError("Thư mục %s đã có và đang được dùng, không ghi đè được.\nĐóng chương trình đang chạy ở đó (hoặc xóa thư mục) rồi thử lại." % dest)
    try:
        os.rename(root, dest)
    except OSError as e:
        shutil.rmtree(tmp, ignore_errors=True)
        raise UpdateError("Không đặt được thư mục bản mới (%s)." % e)
    if root != tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    if not keep_zip:
        try:
            os.remove(zip_path)
        except OSError:
            pass
    return dest


def check_compat(root, windows=None, machine=None, release=None):
    """Kiem tra tuong thich SAU KHI giai nen ban cap nhat (truoc khi chuyen sang): co AutoStudio.exe, du bo thu vien di kem (PyInstaller: _internal + python3xx.dll),
    may Windows 64-bit, Windows 10 tro len. Loi -> UpdateError (ban dang chay giu nguyen)."""
    import platform
    windows = (os.name == "nt") if windows is None else windows
    exe = os.path.join(root, exe_name())
    if not os.path.isfile(exe) or os.path.getsize(exe) < 1024:
        raise UpdateError("Bản cập nhật thiếu %s hoặc tệp hỏng." % exe_name())
    internal = os.path.join(root, "_internal")
    if os.path.isdir(internal):
        names = os.listdir(internal)
        if windows and not any(n.lower().startswith("python3") and n.lower().endswith(".dll") for n in names):
            raise UpdateError("Bản cập nhật thiếu thư viện Python (python3xx.dll) — tệp tải về không đủ, hãy tải lại.")
    if windows:
        mach = (machine if machine is not None else platform.machine()).lower()
        if mach and mach not in ("amd64", "x86_64", "arm64", "aarch64"):
            raise UpdateError("Bản cập nhật chỉ chạy trên Windows 64-bit (máy này: %s)." % mach)
        rel = release if release is not None else platform.release()
        try:
            if rel and int(str(rel).split(".")[0]) < 10:
                raise UpdateError("Bản cập nhật cần Windows 10 hoặc 11 (máy này: Windows %s)." % rel)
        except ValueError:
            pass
    return True


def can_write(path):
    try:
        t = os.path.join(path, ".write_test_%d" % os.getpid())
        open(t, "w").close()
        os.remove(t)
        return True
    except OSError:
        return False


START_BAT = r'''@echo off
chcp 65001 >nul
set "NEW=%(new)s"
set "EXE=%(exe)s"
set "ERR=%(err)s"
rem cho chuong trinh cu thoat han roi mo ban moi
ping -n 3 127.0.0.1 >nul
if exist "%%NEW%%\%%EXE%%" goto run
echo Khong thay chuong trinh moi: %%NEW%%\%%EXE%% > "%%ERR%%"
exit
:run
start "" /D "%%NEW%%" "%%NEW%%\%%EXE%%" --after-restart
exit
'''

START_SH = r'''#!/bin/sh
NEW="%(new)s"; EXE="%(exe)s"; ERR="%(err)s"
sleep 1
chmod +x "$NEW/$EXE" 2>/dev/null
if [ -x "$NEW/$EXE" ]; then exec "$NEW/$EXE" --after-restart; else echo "Khong thay chuong trinh moi" > "$ERR"; fi
'''


def write_start_script(new_dir, windows=None):
    """Tao script mo ban moi sau khi chuong trinh nay thoat (Windows: .bat; nguon khac: .sh de thu). Tra ve (duong dan, lenh chay)."""
    if windows is None:
        windows = os.name == "nt"
    os.makedirs(UPD_DIR, exist_ok=True)
    fields = dict(new=new_dir, exe=exe_name(), err=os.path.join(UPD_DIR, "error.txt"))
    try:
        os.remove(fields["err"])
    except OSError:
        pass
    if windows:
        p = os.path.join(UPD_DIR, "start_new.bat")
        with open(p, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(START_BAT % fields)
        return p, ["cmd", "/c", p]
    p = os.path.join(UPD_DIR, "start_new.sh")
    with open(p, "w", encoding="utf-8") as f:
        f.write(START_SH % fields)
    os.chmod(p, 0o755)
    return p, ["sh", p]


HANDOFF = os.path.join(UPD_DIR, "handoff.json")


def write_handoff(old_dir, new_dir, delete_old):
    """Ghi 'loi nhan' cho BAN MOI: ban cu o dau, co xoa ban cu khong."""
    os.makedirs(UPD_DIR, exist_ok=True)
    with open(HANDOFF, "w", encoding="utf-8") as f:
        json.dump(dict(old_dir=os.path.abspath(old_dir), new_dir=os.path.abspath(new_dir), delete_old=bool(delete_old), tries=0, ts=time.time()), f)


def safe_to_remove(old_dir, app_dir):
    """Chi xoa thu muc ban cu khi CHAC la thu muc chuong trinh Auto Studio khac voi ban dang chay. -> (True, '') | (False, ly do)"""
    old, cur = os.path.abspath(old_dir), os.path.abspath(app_dir)
    nold, ncur = os.path.normcase(old), os.path.normcase(cur)
    if nold == ncur:
        return False, "trùng với bản đang chạy"
    if ncur.startswith(nold.rstrip(os.sep) + os.sep):
        return False, "chứa bản đang chạy"
    if os.path.dirname(old) == old or len(old) <= 3:
        return False, "là thư mục gốc"
    if not os.path.basename(old).lower().startswith(appinfo.SLUG.lower()):
        return False, "tên thư mục không phải của %s" % appinfo.SLUG
    if not os.path.isfile(os.path.join(old, exe_name())):
        return False, "không có %s" % exe_name()
    return True, ""


def _rmtree_retry(path, tries=4, wait=2.0):
    for i in range(tries):
        shutil.rmtree(path, ignore_errors=True)
        if not os.path.exists(path):
            return True
        time.sleep(wait)
    return not os.path.exists(path)


PS_RETARGET = r'''
$old = $env:AS_OLD; $new = $env:AS_NEW; $wd = Split-Path -Parent $new
$sh = New-Object -ComObject WScript.Shell
$n = 0
function Fix($d, $rec) {
  if (-not $d -or -not (Test-Path $d)) { return }
  $items = if ($rec) { Get-ChildItem -Path $d -Filter *.lnk -Recurse -ErrorAction SilentlyContinue } else { Get-ChildItem -Path $d -Filter *.lnk -ErrorAction SilentlyContinue }
  foreach ($f in $items) {
    try {
      $l = $sh.CreateShortcut($f.FullName)
      if ($l.TargetPath -ieq $old) { $l.TargetPath = $new; $l.WorkingDirectory = $wd; $l.IconLocation = $new + ',0'; $l.Save(); $script:n++ }
    } catch {}
  }
}
Fix ([Environment]::GetFolderPath('Desktop')) $false
Fix ([Environment]::GetFolderPath('CommonDesktopDirectory')) $false
Fix ([Environment]::GetFolderPath('Programs')) $true
Fix ([Environment]::GetFolderPath('CommonPrograms')) $true
Write-Output $n
'''


def retarget_shortcuts(old_exe, new_exe, runner=None):
    """Windows: cac loi tat (.lnk) o Desktop / Start Menu dang tro vao old_exe -> tro sang new_exe. Tra ve so loi tat da sua (0 neu khong co / khong phai Windows)."""
    runner = runner or subprocess.run
    cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", PS_RETARGET]
    try:
        r = runner(cmd, env=dict(os.environ, AS_OLD=old_exe, AS_NEW=new_exe), capture_output=True, text=True, timeout=90, creationflags=NOWIN if os.name == "nt" else 0)
        out = (getattr(r, "stdout", "") or "").strip().splitlines()
        return int(out[-1]) if out and out[-1].strip().isdigit() else 0
    except Exception:
        return 0


def finish_after_update(app_dir=None, windows=None, runner=None):
    """GOI LUC KHOI DONG (nen chay trong luong nen). Neu ban nay vua duoc mo sau mot lan cap nhat (co handoff.json tro toi thu muc nay):
    tro lai loi tat, chep device.json neu ban cu co ma ban moi chua co, roi xoa ban cu neu nguoi dung da tich. Tra ve danh sach cau thong bao (de ghi log)."""
    app_dir = os.path.abspath(app_dir or appinfo.APP_DIR)
    try:
        with open(HANDOFF, encoding="utf-8") as f:
            h = json.load(f)
    except (OSError, ValueError):
        return []
    msgs = []

    def drop():
        try:
            os.remove(HANDOFF)
        except OSError:
            pass
    if os.path.normcase(os.path.abspath(h.get("new_dir", ""))) != os.path.normcase(app_dir):
        if time.time() - float(h.get("ts") or 0) > 86400:      # loi nhan cu khong con y nghia (vd. nguoi dung mo lai ban cu)
            drop()
        return msgs
    old_dir = h.get("old_dir", "")
    if windows is None:
        windows = os.name == "nt"
    if windows and old_dir:
        n = retarget_shortcuts(os.path.join(old_dir, exe_name()), os.path.join(app_dir, exe_name()), runner)
        if n:
            msgs.append("Đã chuyển %d lối tắt sang bản mới." % n)
    if h.get("delete_old") and old_dir and os.path.isdir(old_dir):
        ok, why = safe_to_remove(old_dir, app_dir)
        if not ok:
            msgs.append("Không xóa bản cũ (%s): %s" % (old_dir, why))
            drop()
            return msgs
        for fn in ("device.json",):                                # tep rieng nguoi dung dat canh exe: chep sang ban moi neu chua co
            src, dst = os.path.join(old_dir, fn), os.path.join(app_dir, fn)
            if os.path.isfile(src) and not os.path.exists(dst):
                try:
                    shutil.copy2(src, dst)
                    msgs.append("Đã chép %s từ bản cũ sang bản mới." % fn)
                except OSError:
                    pass
        if _rmtree_retry(old_dir):
            msgs.append("Đã xóa bản cũ: %s" % old_dir)
        else:
            h["tries"] = int(h.get("tries") or 0) + 1
            msgs.append("Chưa xóa hết bản cũ (còn tệp đang bị khóa), thử lại lần mở sau: %s" % old_dir)
            if h["tries"] < 5:
                try:
                    with open(HANDOFF, "w", encoding="utf-8") as f:
                        json.dump(h, f)
                except OSError:
                    pass
                return msgs
    drop()
    return msgs


SETUP_BAT = r'''@echo off
chcp 65001 >nul
set "SETUP=%(setup)s"
set "APP=%(app)s"
set "EXE=%(exe)s"
set "ERR=%(err)s"
set "LOG=%(log)s"
echo [%%date%% %%time%%] Bat dau cai ban cap nhat bang trinh cai dat > "%%LOG%%"
rem cho chuong trinh cu thoat han
ping -n 3 127.0.0.1 >nul
"%%SETUP%%" /SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS "/LOG=%(setuplog)s"
if errorlevel 1 goto fail
exit
:fail
echo Trinh cai dat bao loi (ma %%errorlevel%%). Chi tiet: %(setuplog)s > "%%ERR%%"
if exist "%%APP%%\%%EXE%%" start "" /D "%%APP%%" "%%APP%%\%%EXE%%" --after-restart
exit
'''

SETUP_SH = r'''#!/bin/sh
SETUP="%(setup)s"; APP="%(app)s"; EXE="%(exe)s"; ERR="%(err)s"
sleep 1
if sh "$SETUP" /SILENT; then :; else echo "Setup bao loi" > "$ERR"; exec "$APP/$EXE" --after-restart; fi
'''


def write_setup_script(setup_path, app_dir=None, exe=None, windows=None):
    """Script chay Setup.exe /SILENT sau khi chuong trinh thoat (Windows: .bat; nguon khac: .sh de thu). Tra ve (duong dan, lenh chay)."""
    if windows is None:
        windows = os.name == "nt"
    app_dir = app_dir or appinfo.APP_DIR
    cur = exe or (os.path.basename(appinfo.self_cmd()[0]) if appinfo.FROZEN else exe_name())
    os.makedirs(UPD_DIR, exist_ok=True)
    fields = dict(setup=setup_path, app=app_dir, exe=cur, err=os.path.join(UPD_DIR, "error.txt"), log=os.path.join(UPD_DIR, "apply.log"),
                  setuplog=os.path.join(UPD_DIR, "setup.log"))
    try:
        os.remove(fields["err"])
    except OSError:
        pass
    if windows:
        p = os.path.join(UPD_DIR, "run_setup.bat")
        with open(p, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(SETUP_BAT % fields)
        return p, ["cmd", "/c", p]
    p = os.path.join(UPD_DIR, "run_setup.sh")
    with open(p, "w", encoding="utf-8") as f:
        f.write(SETUP_SH % fields)
    os.chmod(p, 0o755)
    return p, ["sh", p]


def launch(cmd):
    """Chay script thay file TACH RIENG khoi chuong trinh (song tiep khi chuong trinh thoat)."""
    if os.name == "nt":
        subprocess.Popen(cmd, cwd=UPD_DIR, creationflags=NOWIN | 0x00000008 | 0x00000200, close_fds=True)
    else:
        subprocess.Popen(cmd, cwd=UPD_DIR, start_new_session=True, close_fds=True)


def prepare_switch(new_dir, old_dir=None, delete_old=False):
    """Che do thu muc rieng: ghi 'loi nhan' cho ban moi + tao script mo ban moi. Tra ve ham goi SAU KHI chuong trinh da dong (de app.exit_then dung)."""
    old_dir = old_dir or appinfo.APP_DIR
    if not os.path.isfile(os.path.join(new_dir, exe_name())):
        raise UpdateError("Không thấy %s trong thư mục bản mới:\n%s" % (exe_name(), new_dir))
    write_handoff(old_dir, new_dir, delete_old)
    _, cmd = write_start_script(new_dir)
    return lambda: launch(cmd)


def prepare_install(setup_path, app_dir=None):
    """Che do Setup.exe: kiem tra tep roi tao script. Tra ve ham goi SAU KHI chuong trinh da dong. (Setup cai vao thu muc nguoi dung, khong can quyen ghi o day.)"""
    if not os.path.isfile(setup_path):
        raise UpdateError("Không thấy tệp cài đặt đã tải: %s" % setup_path)
    _, cmd = write_setup_script(setup_path, app_dir)
    return lambda: launch(cmd)


def last_error(clear=True):
    """Loi cua lan cap nhat truoc (neu script khong chep duoc) - doc 1 lan roi xoa."""
    p = os.path.join(UPD_DIR, "error.txt")
    try:
        t = open(p, encoding="utf-8", errors="replace").read().strip()
    except OSError:
        return ""
    if clear:
        try:
            os.remove(p)
        except OSError:
            pass
    return t


def cleanup():
    """Don rac sau cap nhat: zip / exe cua ban <= ban dang chay trong thu muc tai (giu .part cua ban moi hon de tai tiep), thu muc giai nen dang do (*.part) canh chuong trinh."""
    try:
        cur = parse_ver(appinfo.VERSION)
        for n in os.listdir(UPD_DIR):
            p = os.path.join(UPD_DIR, n)
            m = re.fullmatch(r"(?:new|update)_(.+?)(\.(?:zip|exe)(?:\.part)?)?", n)
            if not m:
                continue
            try:
                v = parse_ver(m.group(1))
            except UpdateError:
                continue
            if v <= cur:
                if os.path.isdir(p):
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    os.remove(p)
    except OSError:
        pass
    try:
        parent = os.path.dirname(os.path.abspath(appinfo.APP_DIR))
        for n in os.listdir(parent):
            if re.fullmatch(re.escape(appinfo.SLUG) + r"_v[0-9][0-9.]*\.part", n) and os.path.isdir(os.path.join(parent, n)):
                shutil.rmtree(os.path.join(parent, n), ignore_errors=True)
    except OSError:
        pass
