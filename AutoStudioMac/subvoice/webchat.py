# -*- coding: utf-8 -*-
"""Gui cau hoi sang trang chat AI (Gemini / ChatGPT / Claude / ...) bang chinh trinh duyet that, doc cau tra loi ve.
- Che do 'web da dang nhap': dung profile rieng cua SubVoice (nho dang nhap).
- Che do 'tab khach': mo mot ngu canh an danh rieng (khong cookie, khong dang nhap) trong cung trinh duyet.
- Nhieu tab chay song song; tab nao xong thi nhan viec tiep ngay (khong cho tab khac).
- Moi tab GIU NGUYEN cuoc tro chuyen: lo tiep theo gui tiep ngay trong cung cuoc (KHONG tai lai trang moi lo); chi mo cuoc moi (tai lai tab) sau khoang reload_lines dong (mac dinh 2000)
  hoac khi tab loi / hang.
- Trong luc AI dang viet, tool doc dan tung khoi da hoan chinh va tra ve ngay (on_partial) de bang xem cap nhat tung dong."""
import os, re, threading, time

from . import browser as br
from . import store
from .store import Cancelled, Fatal
from . import sites as sitelib
from . import modelcache

READ_JS = """(cfg) => {
    const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
    const vis = e => !!(e.offsetParent !== null || (e.getClientRects && e.getClientRects().length));
    const pick = sels => { for (const s of sels) { let l; try { l = document.querySelectorAll(s); } catch (e) { continue; } if (l.length) return Array.from(l); } return []; };
    const own = n => cfg.head && norm(n.innerText).includes(cfg.head);
    let nodes = pick(cfg.resp).filter(n => !own(n));
    if (!nodes.length) nodes = pick(cfg.generic).filter(n => !own(n));
    let text = '';
    if (nodes.length) {
        const last = nodes[nodes.length - 1];
        // Cach 1: rieng cac khoi code (moi khoi MOT lan: lay <code> trong <pre>, khong lay ca <pre> lan <code> nhu truoc nen khong bi nhan doi dong).
        let code = '';
        if (last.tagName === 'PRE') code = last.innerText;
        else {
            const parts = [];
            for (const p of last.querySelectorAll('pre')) { const c = p.querySelector('code'); parts.push((c && c.innerText) ? c.innerText : p.innerText); }
            code = parts.join('\\n');
        }
        // Cach 2: ca khoi tra loi. Trang chat hay doi giao dien (khoi code dung bo soan thao rieng, chi ve phan dang nhin thay...) nen lay cach nao thay NHIEU dong dich hon.
        const whole = last.innerText || '';
        const score = t => (t.match(/^\\s*\\[\\s*\\d{1,6}/gm) || []).length + (t.match(/-->/g) || []).length;
        let best = code, bs = score(code);
        const sw = score(whole);
        if (sw > bs || (!best.trim() && whole.trim())) { best = whole; bs = sw; }
        // Cach 3: cac dong bi dinh lien thanh mot dong (moi dong nam trong mot <span> khong xuong dong...) hoac khong thay dong nao: doc textContent (khong phu thuoc CSS an / hien),
        // tach dong truoc moi nhan [so]. Chi lam khi nhan [so] nhieu gap doi so dong bat dau bang nhan (de khong cat nham so trong ngoac nam giua mot cau dich).
        const marks = t => (t.match(/\\[\\s*\\d{1,6}\\s*\\]/g) || []).length;
        if (!bs || marks(best) > bs * 2 + 1) {
            const src = bs ? best : (last.textContent || '');
            const flat = src.replace(/\\s*(\\[\\s*\\d{1,6}\\s*\\])/g, '\\n$1');
            if (score(flat) > bs) best = flat;
        }
        text = best || '';
    }
    let busy_sel = false, busy_re = false;
    for (const s of cfg.stop) { try { if (Array.from(document.querySelectorAll(s)).some(vis)) { busy_sel = true; break; } } catch (e) {} }
    if (!busy_sel && cfg.stop_re) {
        try {
            const re = new RegExp(cfg.stop_re, 'i');
            busy_re = Array.from(document.querySelectorAll('button,[role="button"]')).some(b => vis(b) && (re.test(b.getAttribute('aria-label') || '') || re.test(norm(b.innerText))));
        } catch (e) {}
    }
    return {n: nodes.length, text: text || '', busy: busy_sel || busy_re, busy_sel: busy_sel};
}"""


# Doc cac muc dang hien trong menu / hop chon model dang MO tren trang (de tu cap nhat danh sach model). Moi muc: tieu de + mo ta, co phai menu con khong, dang duoc chon khong.
LIST_JS = """() => {
    const vis = e => { const r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4) return false;
        const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
    const ROOT = "[role='menu'],[role='listbox'],[role='dialog'],.cdk-overlay-container,.mat-mdc-menu-panel,[data-radix-popper-content-wrapper],[data-radix-menu-content],[data-radix-select-content]";
    const ITEM = "[role='menuitemradio'],[role='menuitem'],[role='option'],[role='radio'],.mat-mdc-menu-item,[data-testid^='model-switcher'],[data-testid*='model-option'],[data-test-id*='mode-option']";
    const roots = Array.from(document.querySelectorAll(ROOT)).filter(vis);
    const checked = el => {
        const a = el.getAttribute('aria-checked') ?? el.getAttribute('aria-selected') ?? el.getAttribute('aria-current');
        if (a === 'true') return true; if (a === 'false') return false;
        if (el.querySelector('[aria-checked="true"],[aria-selected="true"]')) return true;
        return null;
    };
    const popup = el => { const h = el.getAttribute('aria-haspopup'); return (!!h && h !== 'false') || !!el.querySelector('[aria-haspopup]:not([aria-haspopup="false"])'); };
    const seen = new Set(), out = [];
    const take = el => { if (seen.has(el) || !vis(el)) return; seen.add(el);
        const t = (el.innerText || '').trim(); if (!t || t.length > 400) return;
        out.push({text: t, popup: popup(el), checked: checked(el), role: el.getAttribute('role') || el.tagName.toLowerCase()}); };
    for (const root of roots) for (const el of root.querySelectorAll(ITEM)) take(el);
    if (!out.length) for (const root of roots) for (const el of root.querySelectorAll("button,[role='button'],li,a,[tabindex]")) { if ((el.innerText || '').length <= 80) take(el); }
    return out;
}"""


RELOAD_LINES = 2000                                                  # moi tab dich khoang chung nay dong thi tai lai tab (mo cuoc tro chuyen moi)


class WebChat:
    WAIT_LOGIN, WAIT_GUEST, WAIT_GUEST_NOSUPPORT = 240, 60, 45         # giay cho o nhap xuat hien (che do dang nhap cho lau hon de ban kip dang nhap)

    def __init__(self, site, model="", guest=False, hide=False, browser=0, log=print, cancel=None, close_browser=False, gap=0.0, reload_lines=RELOAD_LINES):
        self.site, self.guest, self.hide, self.browser_choice, self.log = site, bool(guest), hide, browser, log
        self.close_browser, self.gap = close_browser, max(0.0, float(gap or 0))
        try:
            self.reload_lines = max(0, int(reload_lines))                    # 0 = tai lai tab sau MOI lo (kieu cu)
        except (TypeError, ValueError):
            self.reload_lines = RELOAD_LINES
        self.conv = {}                                                       # tab k -> so dong da gui trong cuoc tro chuyen dang mo (khong co khoa = phai mo cuoc moi)
        self.cancel = cancel or threading.Event()
        self.spec = sitelib.model_spec(site, model)
        self.pw = self.browser = self.ctx = self.proc = None
        self.own_ctx = False
        self.tabs = []
        self.quiet = False                                                  # True = chay ngam (tu cap nhat model): khong bat nguoi dung dang nhap, cho ngan
        self._cdp, self._hide_t, self._login_wait = {}, 0.0, False          # che do 'Chay nen': phien CDP theo tab, lan thu nho gan nhat, dang cho ban dang nhap (tam ngung thu nho)
        self.inputs = list(site.get("input", [])) + [s for s in sitelib.GENERIC["input"] if s not in site.get("input", [])]

    # ------------------------------------------------------------------ ket noi
    def start(self):
        from playwright.sync_api import sync_playwright
        self.pw = sync_playwright().start()
        self.browser, self.proc = br.connect(self.pw, self.browser_choice, self.site.get("url") or "about:blank", log=self.log, hide=self.hide)
        if self.guest:
            self.ctx = self.browser.new_context()          # ngu canh an danh: khong cookie => khong dang nhap
            self.own_ctx = True
            if not self.site.get("guest", True):
                self.log("⚠ %s thường yêu cầu đăng nhập, chế độ tab khách có thể không dùng được (nếu lỗi hãy chọn 'Web đã đăng nhập')." % self.site.get("name"))
        else:
            self.ctx = self.browser.contexts[0] if self.browser.contexts else self.browser.new_context()
        self.tabs = []
        self.conv = {}
        self._hide(force=True)

    def stop(self):
        try:
            if self.own_ctx and self.ctx:
                self.ctx.close()
            else:                                           # dong cac tab phu da mo (giu lai tab dau de lan sau dung lai)
                for p in self.tabs[1:]:
                    try:
                        p.close()
                    except Exception:
                        pass
        except Exception:
            pass
        if self.close_browser and self.browser is not None:       # tra lai RAM: dong han trinh duyet rieng cua SubVoice (dang nhap van duoc nho)
            try:
                self.browser.new_browser_cdp_session().send("Browser.close")
            except Exception:
                pass
        try:
            if self.pw:
                self.pw.stop()
        except Exception:
            pass

    def self_test(self):
        """Thu mo trinh duyet + trang chat + tim o nhap (khong gui gi). Tra ve chuoi mo ta ket qua; loi thi raise."""
        try:
            self.start()
            g = self._tab(0)
            self._prepare(g)
            return "Trình duyệt mở được, thấy ô nhập của %s (%s%s)." % (self.site.get("name"), "tab khách" if self.guest else "web đã đăng nhập",
                                                                       (", model: %s" % self.spec["label"]) if self.spec.get("match") or self.spec.get("param") else "")
        finally:
            self.stop()

    def _check(self):
        if self.cancel.is_set():
            raise Cancelled("Đã dừng")

    def _sleep(self, sec):
        """Cho 'sec' giay NHUNG van xu ly su kien cua Playwright (time.sleep thuan se lam dung su kien => khong thay tab moi mo)."""
        self._hide()                                         # 'Chay nen': cua so nao tu hien lai (tai trang, mo tab...) thi thu nho lai ngay
        pg = self.tabs[0] if self.tabs else (self.ctx.pages[0] if self.ctx is not None and self.ctx.pages else None)
        try:
            if pg is not None:
                pg.wait_for_timeout(int(sec * 1000))
                return
        except Exception:
            pass
        time.sleep(sec)

    # ------------------------------------------------------------------ tab
    def _tab(self, k):
        host = re.sub(r"^https?://", "", self.site.get("url", "")).split("/")[0]
        while len(self.tabs) <= k:
            self._check()
            if self.guest:
                self.tabs.append(self.ctx.new_page())
                self._hide(force=True)
                continue
            if not self.tabs and host:                      # dung lai tab da mo san toi trang nay (neu co)
                pg = next((p for p in self.ctx.pages if host in (p.url or "")), None)
                if pg is not None:
                    self.tabs.append(pg)
                    continue
            known = set(id(p) for p in self.ctx.pages)
            try:
                cs = self.browser.new_browser_cdp_session()
                cs.send("Target.createTarget", dict({"url": self.site.get("new_url") or "about:blank"}, **({"background": True} if self.hide else {})))
            except Exception as e:
                self.log("  mở tab bằng CDP lỗi (%s), thử cách khác" % str(e)[:60])
                self.tabs.append(self.ctx.new_page())
                continue
            gp, t0 = None, time.time()
            while time.time() - t0 < 25 and gp is None:
                self._check()
                for p in self.ctx.pages:
                    if id(p) not in known and p not in self.tabs:
                        gp = p
                        break
                if gp is None:
                    self._sleep(0.3)
            if gp is None:
                raise RuntimeError("Không mở được tab thứ %d" % (k + 1))
            self.tabs.append(gp)
            self._hide(force=True)
        return self.tabs[k]

    def _front(self, g):
        try:                                                # de tab nen van chay binh thuong (khong bi trinh duyet lam cham)
            s = self.ctx.new_cdp_session(g)
            for m, a in (("Emulation.setFocusEmulationEnabled", {"enabled": True}), ("Page.setWebLifecycleState", {"state": "active"})):
                try:
                    s.send(m, a)
                except Exception:
                    pass
        except Exception:
            pass
        if self.hide:
            self._hide(g, force=True)
        else:
            try:
                g.bring_to_front()
            except Exception:
                pass

    def _hide(self, g=None, force=False):
        """'Chay nen': GIU cua so trinh duyet THU NHO xuong taskbar. Cua so co the tu hien lai moi khi tai trang / mo tab / tab moi nen duoc goi sau moi buoc
        do va dinh ky (tu _sleep, toi da ~0.6 giay 1 lan). Tam ngung khi dang cho ban dang nhap (ban can thay cua so)."""
        if not self.hide or self._login_wait:
            return
        now = time.time()
        if not force and now - self._hide_t < 0.6:
            return
        self._hide_t = now
        try:
            pages = [g] if g is not None else (list(self.tabs) or (list(self.ctx.pages) if self.ctx is not None else []))
        except Exception:
            return
        seen = set()
        for pg in pages:
            try:
                s = self._cdp.get(id(pg))
                if s is None:
                    s = self._cdp[id(pg)] = self.ctx.new_cdp_session(pg)
                w = s.send("Browser.getWindowForTarget", {})
                if w["windowId"] in seen:
                    continue
                seen.add(w["windowId"])
                if (w.get("bounds") or {}).get("windowState") != "minimized":
                    s.send("Browser.setWindowBounds", {"windowId": w["windowId"], "bounds": {"windowState": "minimized"}})
            except Exception:
                self._cdp.pop(id(pg), None)

    # ------------------------------------------------------------------ thao tac tren trang
    def _find_box(self, g):
        for s in self.inputs:
            try:
                loc = g.locator(s)
                for i in range(min(loc.count(), 4)):
                    if loc.nth(i).is_visible():
                        return loc.nth(i)
            except Exception:
                pass
        return None

    def _dismiss(self, g):
        try:
            loc = g.get_by_role("button", name=re.compile(self.site.get("dismiss") or sitelib.GENERIC["dismiss"], re.I))
            for i in range(min(loc.count(), 3)):
                if loc.nth(i).is_visible():
                    loc.nth(i).click(timeout=1500)
                    self._sleep(0.8)
        except Exception:
            pass

    def _target_url(self):
        mu, p = self.site.get("model_url"), self.spec.get("param")
        if mu and p:
            return mu.format(param=p)
        return self.site.get("new_url") or self.site.get("url")

    @staticmethod
    def _find_menu_item(g, rx, opener):
        """Muc menu khop rx. Uu tien phan tu nam trong menu/hop thoai noi (tranh bam nham nut mo menu, vi nut do cung ghi ten model dang chon,
        vd 'Argon'); bo qua phan tu trung vi tri voi nut mo menu."""
        try:
            ob = opener.bounding_box()
        except Exception:
            ob = None

        def same(el):
            if not ob:
                return False
            try:
                b = el.bounding_box()
            except Exception:
                return False
            return bool(b) and abs(b["x"] - ob["x"]) < 2 and abs(b["y"] - ob["y"]) < 2 and abs(b["width"] - ob["width"]) < 2

        def first_ok(loc):
            for i in range(min(loc.count(), 8)):
                el = loc.nth(i)
                try:
                    if el.is_visible() and not same(el):
                        return el
                except Exception:
                    pass
            return None
        scopes = [g.locator("[role='menu'], [role='listbox'], [role='dialog'], .cdk-overlay-container, .mat-mdc-menu-panel"), g]
        for sc in scopes:
            for role in ("menuitemradio", "menuitem", "option", "button"):
                el = first_ok(sc.get_by_role(role, name=rx))
                if el is not None:
                    return el
            el = first_ok(sc.get_by_text(rx))
            if el is not None:
                return el
        return None

    CHECKED_JS = """el => {
        const a = el.getAttribute('aria-checked') ?? el.getAttribute('aria-selected') ?? el.getAttribute('aria-current');
        if (a === 'true') return true;
        if (a === 'false') return false;
        if (el.querySelector('[aria-checked="true"],[aria-selected="true"]')) return true;
        if (el.querySelector('[aria-checked="false"],[aria-selected="false"]')) return false;
        const ic = el.querySelector('mat-icon,.mat-icon,.material-icons');
        if (ic && /^\\s*(check|done|check_circle|radio_button_checked)\\s*$/.test(ic.textContent || '')) return true;
        if (/(^|\\s)(selected|checked|is-selected|is-checked|active|mdc-list-item--selected)(\\s|$)/.test(el.className && el.className.baseVal === undefined ? el.className : '')) return true;
        return null;
    }"""

    def _find_opener(self, g):
        for s in self.site.get("model_open", []):
            try:
                loc = g.locator(s)
                for i in range(min(loc.count(), 4)):
                    if loc.nth(i).is_visible():
                        return loc.nth(i)
            except Exception:
                pass
        if self.site.get("model_open_names"):
            btn = g.get_by_role("button", name=re.compile(self.site["model_open_names"], re.I))
            for i in range(min(btn.count(), 8)):
                if btn.nth(i).is_visible():
                    return btn.nth(i)
        return None

    def _checked(self, item):
        """True = muc model nay dang duoc chon, False = chua, None = trang khong cho biet."""
        try:
            return item.evaluate(self.CHECKED_JS)
        except Exception:
            return None

    def _pick_model(self, g):
        """Chon DUNG model nguoi dung da chon (menu tren trang), roi mo lai menu de XAC NHAN. Khong chon duoc sau 3 lan thi dung han (Fatal)
        thay vi am tham dich bang model khac. Khong ap dung khi chon 'Mac dinh' hoac khi model di theo tham so URL."""
        want = self.spec.get("match")
        if not want or (self.site.get("model_url") and self.spec.get("param")):
            return
        rx, label, why = re.compile(want, re.I), self.spec.get("label") or want, ""
        for attempt in range(1, 4):
            self._check()
            try:
                opener = self._find_opener(g)
                if opener is None:
                    raise RuntimeError("không thấy nút chọn model")
                opener.click(timeout=2500)
                self._sleep(0.8)
                names = self._harvest(g)                          # menu dang mo: doc luon danh sach model that cua trang va luu lai (tu cap nhat)
                item = self._find_menu_item(g, rx, opener)
                if item is None:
                    raise RuntimeError("menu model không có mục nào khớp '%s'; menu trang đang có: %s" % (label, ", ".join(names) if names else "(không đọc được)"))
                st = self._checked(item)
                if st is not True:
                    item.click(timeout=2500)
                    self._sleep(0.9)
                    st = self._verify_model(g, rx, opener)
                    if st is False:
                        raise RuntimeError("đã bấm nhưng trang vẫn chưa chuyển sang model đó")
                else:
                    try:
                        g.keyboard.press("Escape")
                    except Exception:
                        pass
                if not getattr(self, "_model_logged", False):
                    self._model_logged = True
                    self.log("  model trên trang: %s %s" % (label, "✓ (đã xác nhận)" if st is True else "(đã chọn; trang không cho xác nhận lại được)"))
                return
            except Cancelled:
                raise
            except Exception as e:
                why = str(e)[:260]
                try:
                    g.keyboard.press("Escape")
                except Exception:
                    pass
                self._sleep(1.0)
        self._dump(g, "model")
        raise Fatal("Không chọn được model '%s' trên %s (%s). Đã DỪNG để không dịch nhầm bằng model khác — kiểm tra tài khoản có model đó chưa, "
                    "gõ lại đúng tên trong ô Model, hoặc chọn 'Mặc định (giữ nguyên)'. Ảnh chụp: %s" % (label, self.site.get("name"), why, store.DEBUG))

    def _menu_raw(self, g):
        try:
            return g.evaluate(LIST_JS) or []
        except Exception:
            return []

    def _harvest(self, g):
        """Menu model dang MO: doc cac model that, luu vao models_cache.json (neu co tu 2 model tro len). Tra ve danh sach ten (de bao loi cho de hieu)."""
        try:
            items = modelcache.clean(self._menu_raw(g))
            names = [i["title"] for i in items]
            key = self.site.get("key")
            if len(items) >= 2 and key and key != "custom":
                if modelcache.save(key, items) and not getattr(self, "_harvest_logged", False):
                    self._harvest_logged = True
                    self.log("  danh sách model của %s đã được cập nhật theo trang: %s" % (self.site.get("name"), ", ".join(names)))
            return names
        except Exception:
            return []

    def list_models(self, g):
        """Mo menu chon model tren trang, doc cac muc, dong menu. Tra ve danh sach tho (chua loc); khong co nut chon model thi raise."""
        opener = self._find_opener(g)
        if opener is None:
            raise RuntimeError("không thấy nút chọn model trên %s (trang này có thể không có menu model, hoặc giao diện đã đổi)" % self.site.get("name"))
        raw = []
        for wait in (1.0, 1.8, 2.5):
            self._check()
            try:
                opener.click(timeout=2500)
            except Exception:
                pass
            self._sleep(wait)
            raw = self._menu_raw(g)
            if len(modelcache.clean(raw)) >= 1:
                break
            try:
                g.keyboard.press("Escape")
            except Exception:
                pass
            self._sleep(0.5)
        try:
            g.keyboard.press("Escape")
        except Exception:
            pass
        self._sleep(0.4)
        return raw

    def _verify_model(self, g, rx, opener):
        """Mo lai menu, doc trang thai muc model vua chon. True/False/None (khong biet). Luon dong menu sau do."""
        res = None
        try:
            if self._find_menu_item(g, rx, opener) is None:      # menu da dong sau khi chon -> mo lai
                opener.click(timeout=2500)
                self._sleep(0.8)
            item = self._find_menu_item(g, rx, opener)
            if item is not None:
                res = self._checked(item)
        except Exception:
            res = None
        try:
            g.keyboard.press("Escape")
        except Exception:
            pass
        self._sleep(0.4)
        return res

    def _prepare(self, g):
        """Mo cuoc tro chuyen moi tren tab g va cho o nhap (neu chua dang nhap thi cho ban dang nhap)."""
        try:
            g.goto(self._target_url(), wait_until="commit" if self.hide else "domcontentloaded", timeout=60000)
            if self.hide:                                    # 'Chay nen': thu nho cua so NGAY khi trang bat dau tai (khong doi tai xong), roi moi cho tai
                self._hide(g, force=True)
                g.wait_for_load_state("domcontentloaded", timeout=60000)
        except Exception as e:
            self.log("  tải trang chậm/lỗi: %s" % str(e)[:100])
        self._hide(g, force=True)
        self._sleep(1.5)
        wait = self.WAIT_GUEST_NOSUPPORT if (self.guest and not self.site.get("guest", True)) else (self.WAIT_GUEST if self.guest else self.WAIT_LOGIN)
        if self.quiet:
            wait = min(wait, 40)
        box, t0, n, warned = None, time.time(), 0, False
        while time.time() - t0 < wait:
            self._check()
            box = self._find_box(g)
            if box is not None:
                self._login_wait = False
                self._front(g)
                self._pick_model(g)
                return self._find_box(g) or box
            n += 1
            if n % 3 == 0:
                self._dismiss(g)
            try:
                u = g.url or ""
            except Exception:
                u = ""
            if any(x in u for x in self.site.get("login_urls", [])) and not warned and not self.guest:
                if self.quiet:
                    raise Fatal("chưa đăng nhập %s (bấm «🔑 Đăng nhập» rồi cập nhật model lại)" % self.site.get("name"))
                self.log("Chưa đăng nhập %s: hãy đăng nhập trong cửa sổ trình duyệt vừa mở… (đang chờ tối đa %d giây)" % (self.site.get("name"), wait))
                self._login_wait = True                          # can dang nhap: hien cua so + tam ngung thu nho cho toi khi dang nhap xong
                try:
                    g.bring_to_front()
                except Exception:
                    pass
                warned = True
            self._sleep(1.5)
        self._dump(g, "nobox")
        if self.guest:
            raise Fatal("Không thấy ô nhập của %s ở chế độ tab khách (trang có thể bắt đăng nhập hoặc giao diện đã đổi). Thử chọn 'Web đã đăng nhập'. Ảnh chụp: %s" % (self.site.get("name"), store.DEBUG))
        raise Fatal("Không thấy ô nhập của %s — bạn đã đăng nhập chưa? (xem ảnh chụp trong %s; nếu giao diện trang đã đổi, sửa selector trong sites.json)" % (self.site.get("name"), store.DEBUG))

    def _resume(self, g):
        """Tiep tuc cuoc tro chuyen dang mo tren tab g, KHONG tai lai trang: tra ve o nhap neu trang van dung duoc, nguoc lai None (se mo cuoc moi)."""
        try:
            box = self._find_box(g)
            if box is None:
                return None
            self._front(g)
            return box
        except Exception:
            return None

    def _cfg(self, head=""):
        s = self.site
        return {"resp": list(s.get("resp", [])), "generic": list(s.get("resp_generic", sitelib.GENERIC["resp_generic"])), "stop": list(s.get("stop", [])),
                "stop_re": s.get("stop_names") or "", "head": head}

    def _send(self, g, box, text):
        head = re.sub(r"\s+", " ", text).strip()[:60]
        cfg = self._cfg(head)
        r0 = g.evaluate(READ_JS, cfg)
        before = r0["n"]
        self._last_base = r0.get("text") or ""                       # cau tra loi cuoi TRUOC khi gui: trang chat dai co the bo bot tin cu nen chi dem so khoi tra loi thi khong du de nhan ra cau tra loi moi
        box.click()
        self._sleep(0.3)
        try:
            g.keyboard.insert_text(text)
        except Exception:
            box.fill(text)
        self._sleep(1.2)
        sent = False
        for s in self.site.get("send", []):
            try:
                loc = g.locator(s)
                for i in range(min(loc.count(), 3)):
                    if loc.nth(i).is_visible() and loc.nth(i).is_enabled():
                        loc.nth(i).click(timeout=3000)
                        sent = True
                        break
            except Exception:
                pass
            if sent:
                break
        if not sent:
            try:
                loc = g.get_by_role("button", name=re.compile(self.site.get("send_names") or sitelib.GENERIC["send_names"], re.I))
                for i in range(min(loc.count(), 4)):
                    if loc.nth(i).is_visible() and loc.nth(i).is_enabled():
                        loc.nth(i).click(timeout=3000)
                        sent = True
                        break
            except Exception:
                pass
        if not sent:
            g.keyboard.press("Enter")
        return before, cfg

    def _poll(self, job):
        g = job["g"]
        sel_busy = False
        try:
            r = g.evaluate(READ_JS, job["cfg"])
            txt = r.get("text") or ""
            # Cau tra loi MOI = co THEM khoi tra loi, hoac khoi cuoi doi noi dung so voi luc truoc khi gui (trang chat dai tu bo bot tin cu thi so khoi khong tang)
            fresh = r["n"] > job["before"] or (bool(txt.strip()) and txt != job.get("base", ""))
            cur = txt if fresh else ""
            busy = bool(r["busy"])
            sel_busy = bool(r.get("busy_sel"))
            job["info"] = (r["n"], len(txt), busy, fresh)
            job["err"] = ""
        except Exception as e:
            cur, busy = "", True
            msg = str(e).strip()
            job["err"] = (msg.splitlines()[0][:160] if msg else e.__class__.__name__)
        if busy:
            job["saw_busy"] = True
        changed = cur != job["last"]
        job["last"] = cur
        if cur and changed:
            job["stable"] = 0
            job["still"] = 0
            return cur, False
        if cur:
            job["still"] += 1
        # 'Dang viet' co the do bang nut Dung theo TEN (chu 'Dung' / 'Stop' o mot nut nao do khong lien quan). Neu nut Dung THAT cua trang (theo selector) khong con
        # ma noi dung da dung yen ~12 giay thi coi nhu AI viet xong, khong cho den het gio.
        if busy and not sel_busy and cur and job["still"] >= 12 and self.site.get("stop"):
            busy = False
        if cur and not busy:
            job["stable"] += 1
            if job["stable"] >= (2 if job["saw_busy"] else 4):
                return cur, True
        else:
            job["stable"] = 0
        return None, False

    def _wait_note(self, job):
        """Cho lau ma chua doc duoc chu nao: ghi ro tool thay gi tren trang (de biet loi o dau) va chup trang lai mot lan."""
        now = time.time()
        if now - job["t0"] < 25 or now - job["last_note"] < 30:
            return
        job["last_note"] = now
        info = job.get("info")
        if job.get("err"):
            why = "không đọc được trang (%s)" % job["err"]
        elif info:
            n, ln, busy, fresh = info
            why = "trang có %d khối trả lời, đọc được %d ký tự, %s, %s" % (n, ln, "đang viết" if busy else "không thấy nút Dừng",
                                                                         "là câu trả lời mới" if fresh else "chưa thấy câu trả lời mới")
        else:
            why = "chưa đọc được gì"
        self.log("  tab %d: đã chờ %d giây mà chưa nhận được chữ nào — %s" % (job.get("tab", 0) + 1, int(now - job["t0"]), why))
        if not job.get("dumped"):
            job["dumped"] = True
            self._dump(job["g"], "wait%d" % job["idx"])
            self.log("  (đã chụp trang và lưu mã trang vào thư mục %s để kiểm tra)" % store.DEBUG)

    def _dump(self, g, tag):
        try:
            os.makedirs(store.DEBUG, exist_ok=True)
            base = os.path.join(store.DEBUG, "%s_%s_%d" % (self.site.get("key", "web"), tag, int(time.time())))
            g.screenshot(path=base + ".png")
            with open(base + ".html", "w", encoding="utf-8") as f:
                f.write(g.content()[:2_000_000])
        except Exception:
            pass

    # ------------------------------------------------------------------ hoi
    def ask_many(self, texts, n_tabs=1, timeout=420, on_done=None, on_partial=None, weight=None):
        """Gui cac cau hoi trong danh sach 'texts' (on_done co the them cau hoi moi vao cuoi danh sach), toi da n_tabs tab chay cung luc.
        Tab nao xong thi nhan viec tiep ngay. on_done(idx, ket_qua|Exception); on_partial(idx, van_ban_dang_viet). Tra ve {idx: ket_qua|Exception}.
        weight(idx) = so dong cua cau hoi idx (mac dinh 1): moi tab gui tiep trong CUNG cuoc tro chuyen, chi tai lai trang (cuoc moi) khi da gui qua reload_lines dong, hoac khi tab loi."""
        n = max(1, min(int(n_tabs or 1), 12))
        results, active, nxt = {}, {}, 0
        poll_gap = 1.0
        while True:
            self._check()
            for k in range(n):                                      # giao viec cho tab ranh
                if k in active or nxt >= len(texts):
                    continue
                idx, nxt = nxt, nxt + 1
                try:
                    w = max(1, int(weight(idx))) if weight else 1
                except Exception:
                    w = 1
                try:
                    g = self._tab(k)
                    used = self.conv.get(k)
                    box = self._resume(g) if (used is not None and self.reload_lines > 0 and used + w <= self.reload_lines) else None
                    if box is None:
                        if used:
                            self.log("  tab %d: đã gửi %d dòng trong cuộc trò chuyện này → tải lại tab, mở cuộc trò chuyện mới" % (k + 1, used))
                        box = self._prepare(g)
                        used = 0
                    self.conv[k] = used + w
                    before, cfg = self._send(g, box, texts[idx])
                    if self.gap:
                        self._sleep(self.gap)
                    active[k] = dict(idx=idx, g=g, before=before, base=getattr(self, "_last_base", ""), cfg=cfg, last="", stable=0, saw_busy=False, still=0, t0=time.time(),
                                     seen_text=False, last_note=time.time(), dumped=False, err="", info=None, tab=k)
                except (Cancelled, Fatal):
                    raise
                except Exception as e:
                    self.conv.pop(k, None)                          # tab loi: lo sau mo lai trang moi
                    results[idx] = e
                    if on_done:
                        on_done(idx, e)
            if not active:
                if nxt >= len(texts):
                    break
                continue
            self._sleep(poll_gap)
            for k, j in list(active.items()):
                txt, done = self._poll(j)
                if txt:
                    j["seen_text"] = True
                if not done and not j["seen_text"]:
                    self._wait_note(j)
                if txt and not done and on_partial:
                    try:
                        on_partial(j["idx"], txt)
                    except Exception as e:
                        store.log("on_partial loi: %s" % e)
                if done:
                    results[j["idx"]] = txt
                    del active[k]
                    if on_done:
                        on_done(j["idx"], txt)
                elif time.time() - j["t0"] > timeout:
                    self.conv.pop(k, None)                          # tab treo: lo sau mo lai trang moi
                    self._dump(j["g"], "timeout%d" % j["idx"])
                    err = RuntimeError("%s không trả lời (quá %d giây)" % (self.site.get("name"), timeout))
                    results[j["idx"]] = err
                    del active[k]
                    if on_done:
                        on_done(j["idx"], err)
        return results


def fetch_models(site, browser=0, guest=False, hide=True, log=print, cancel=None, quiet=False, close_browser=True):
    """Mo trinh duyet (dung session da dang nhap), vao trang chat, doc menu model, luu vao models_cache.json. Tra ve [{title, desc}] doc duoc; khong doc duoc thi raise.
    quiet=True: chay ngam, chua dang nhap thi bo qua (khong bat dang nhap)."""
    if not site.get("url"):
        raise RuntimeError("chưa có địa chỉ trang")
    wc = WebChat(site, model="", guest=guest, hide=hide, browser=browser, log=log, cancel=cancel, close_browser=close_browser)
    wc.quiet = quiet
    try:
        wc.start()
        g = wc._tab(0)
        wc._prepare(g)
        items = modelcache.clean(wc.list_models(g))
    finally:
        wc.stop()
    if not items:
        raise RuntimeError("menu model của %s không có mục nào đọc được" % site.get("name"))
    if site.get("key") != "custom":
        modelcache.save(site.get("key"), items)
    return items
