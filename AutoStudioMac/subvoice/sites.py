# -*- coding: utf-8 -*-
"""Ho so cac trang chat AI (Gemini, ChatGPT, Claude, ...): dia chi, o nhap, nut gui/dung, noi doc cau tra loi, danh sach model.
Giao dien web hay doi, nen: (1) moi buoc co phuong an du phong chung, (2) ban co the sua / them trang trong SubVoiceData/sites.json
(chi can ghi cac muc muon doi; muc nao thieu se lay mac dinh)."""
import copy, json, os, re

from . import store
from . import modelcache

DEFAULT_MODEL = "Mặc định (giữ nguyên)"

GENERIC = {
    "name": "Trang khác",
    "url": "",
    "new_url": "",                 # dia chi mo cuoc tro chuyen moi (mac dinh = url)
    "guest": True,                 # trang co cho dung khi chua dang nhap khong
    "input": ["#prompt-textarea", "rich-textarea div.ql-editor", "div.ql-editor[contenteditable='true']", "div.ProseMirror[contenteditable='true']",
              "div[role='textbox'][contenteditable='true']", "textarea", "[contenteditable='true']"],
    "send": [],                    # selector nut gui (de trong = tim nut ten 'Gui/Send', khong co thi nhan Enter)
    "send_names": r"^\s*(gửi|send)(?!.*(feedback|phản hồi|đánh giá))",
    "stop": [],                    # selector nut dung (hien khi AI dang tra loi)
    "stop_names": r"^\s*(dừng|stop)",
    "resp": [],                    # selector khung cau tra loi cua AI (tin nhan cuoi cung duoc doc)
    "resp_generic": ["[data-message-author-role='assistant']", "message-content", ".model-response-text", ".markdown", ".prose", "pre"],
    "login_urls": ["accounts.google", "/login", "/signin", "/sign-in", "/sign_in", "/auth", "ServiceLogin"],
    "dismiss": r"^(không, cảm ơn|no thanks|got it|đã hiểu|tiếp tục|continue|dismiss|đóng|close|bỏ qua|skip|đồng ý|i agree|accept all|chấp nhận tất cả|"
               r"stay logged out|ở lại trạng thái đăng xuất|tiếp tục mà không đăng nhập|continue as guest|reject all|từ chối tất cả)$",
    "model_open": [],              # selector nut mo menu chon model
    "model_open_names": "",        # hoac ten nut (regex)
    "model_url": "",               # mau URL co tham so model, vd https://chatgpt.com/?model={param}
    "models": [{"label": DEFAULT_MODEL, "match": "", "param": ""}],
    "note": "",
}

BUILTIN = {
    "gemini": {
        "name": "Gemini (gemini.google.com)",
        "url": "https://gemini.google.com/app",
        "guest": True,
        "resp": ["message-content"],
        "stop": ["button.stop", "button[aria-label*='Dừng']", "button[aria-label*='Stop']"],
        # Nut mo menu model co the ghi ten model dang chon (vd "Argon", "3.1 Pro", "Flash"), nen khop ca ten phien ban lan cac tu khoa cu.
        "model_open_names": r"(hydrogen|argon|carbon|flash|\bpro\b|nhanh|trợ giúp|lập trình|việc phức tạp|tư duy|thinking|fast|\d\.\d|mô hình|model|chế độ|mode)",
        "model_open": ["[data-test-id='bard-mode-menu-button']", "button.input-area-switch"],
        # Menu model cua Gemini web (11/2026): "3.5 Flash-Lite", "4 Hydrogen", "4 Argon", "4 Carbon" (+ muc 'Cấp độ tư duy' la menu con, KHONG phai model).
        # DANH SACH NAY CHI LA DU PHONG: tool tu MO MENU tren trang that, doc cac model dang hien va luu lai (xem modelcache.py), danh sach doc duoc se de len danh sach nay.
        # Moi muc tren trang co 2 dong: ten che do tieng Viet (vd 'Lập trình & phân tích') + TEN MODEL (vd '4 Argon'); o Model hien TEN MODEL, 'match' chi dua vao ten model. Model moi chua co thi go thang ten vao o Model.
        "models": [
            {"label": DEFAULT_MODEL, "match": "", "param": ""},
            {"label": "3.5 Flash-Lite", "match": r"3\.5[\s\S]*flash[\s\-]*lite", "param": ""},
            {"label": "4 Hydrogen", "match": r"hydrogen", "param": ""},
            {"label": "4 Argon", "match": r"argon", "param": ""},
            {"label": "4 Carbon", "match": r"carbon", "param": ""},
        ],
        "note": "Danh sách model được tool tự đọc từ menu model trên trang Gemini (bấm «⟳ Cập nhật model» hoặc cứ mở tab / dịch là tự cập nhật). Model mới chưa có trong danh sách thì gõ thẳng tên vào ô Model.",
    },
    "chatgpt": {
        "name": "ChatGPT (chatgpt.com)",
        "url": "https://chatgpt.com/",
        "guest": True,
        "input": ["#prompt-textarea", "div#prompt-textarea", "textarea[name='prompt-textarea']"],
        "send": ["button[data-testid='send-button']"],
        "stop": ["button[data-testid='stop-button']"],
        "resp": ["div[data-message-author-role='assistant']", "[data-turn='assistant']", "article[data-testid^='conversation-turn'] .markdown"],
        "login_urls": ["auth.openai.com", "/auth/login", "/log-in"],
        "model_url": "https://chatgpt.com/?model={param}",
        "model_open": ["button[data-testid='model-switcher-dropdown-button']"],
        "model_open_names": r"\b(gpt[\s\-]*\d|chatgpt|model|mô hình|thinking|instant)\b",
        "models": [
            {"label": DEFAULT_MODEL, "match": "", "param": ""},
            {"label": "GPT-5", "match": r"gpt[\s\-]*5(?![\s\-]*mini)", "param": "gpt-5"},
            {"label": "GPT-5 mini", "match": r"gpt[\s\-]*5[\s\-]*mini", "param": "gpt-5-mini"},
            {"label": "GPT-4o", "match": r"gpt[\s\-]*4o(?![\s\-]*mini)", "param": "gpt-4o"},
            {"label": "GPT-4o mini", "match": r"gpt[\s\-]*4o[\s\-]*mini", "param": "gpt-4o-mini"},
        ],
        "note": "Khi chưa đăng nhập, ChatGPT tự chọn model và giới hạn số tin nhắn.",
    },
    "claude": {
        "name": "Claude (claude.ai)",
        "url": "https://claude.ai/new",
        "guest": False,
        "input": ["div[contenteditable='true'].ProseMirror", "[data-testid='chat-input']", "div[role='textbox'][contenteditable='true']"],
        "send": ["button[aria-label='Send message']", "button[aria-label='Send Message']"],
        "stop": ["button[aria-label='Stop response']", "button[aria-label='Stop Response']"],
        "resp": ["[data-testid='assistant-message']", "div.font-claude-response", "div.font-claude-message", "div[data-is-streaming]"],
        "login_urls": ["claude.ai/login", "/login", "magic-link"],
        "model_open": ["button[data-testid='model-selector-dropdown']"],
        "model_open_names": r"(sonnet|opus|haiku|fable|mythos|\bmodel\b|mô hình)",
        "models": [
            {"label": DEFAULT_MODEL, "match": "", "param": ""},
            {"label": "Sonnet", "match": r"sonnet", "param": ""},
            {"label": "Opus", "match": r"opus", "param": ""},
            {"label": "Haiku", "match": r"haiku", "param": ""},
        ],
        "note": "Claude web yêu cầu đăng nhập (không có chế độ khách).",
    },
    "deepseek": {
        "name": "DeepSeek (chat.deepseek.com)",
        "url": "https://chat.deepseek.com/",
        "guest": False,
        "input": ["textarea#chat-input", "textarea"],
        "resp": [".ds-markdown", ".ds-markdown--block"],
        "login_urls": ["/sign_in", "/login"],
        "note": "DeepSeek web yêu cầu đăng nhập.",
    },
    "copilot": {
        "name": "Copilot (copilot.microsoft.com)",
        "url": "https://copilot.microsoft.com/",
        "guest": True,
        "input": ["textarea#userInput", "textarea"],
        "send": ["button[data-testid='submit-button']", "button[aria-label='Submit message']"],
        "resp": ["div[data-content='ai-message']", "[data-content='ai-message']"],
        "model_open_names": r"(smart|think deeper|quick response|chế độ|\bmode\b|gpt[\s\-]*\d|\bmodel\b)",
    },
    "custom": {
        "name": "Trang khác (tự nhập địa chỉ)",
        "url": "",
        "note": "Nhập địa chỉ trang chat. Nếu không đọc được câu trả lời, sửa selector trong sites.json (xem README).",
    },
}

ORDER = ["gemini", "chatgpt", "claude", "deepseek", "copilot", "custom"]


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = copy.deepcopy(v)
    return out


def user_sites():
    try:
        with open(store.SITES, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def all_sites():
    """-> {khoa: ho so day du} theo thu tu hien thi (ho so tu sites.json de len ho so co san)."""
    user = {k: v for k, v in user_sites().items() if isinstance(v, dict) and not str(k).startswith("_")}
    out = {}
    keys = [k for k in ORDER if k != "custom"] + [k for k in user if k not in ORDER] + ["custom"]
    for k in keys:
        base = _merge(GENERIC, BUILTIN.get(k, {}))
        prof = _merge(base, user.get(k, {}))
        prof["key"] = k
        if "models" not in (user.get(k) or {}):                       # tu sua 'models' trong sites.json thi giu nguyen; con lai de len bang danh sach DOC TU TRANG
            try:
                prof["models"] = modelcache.merge(k, prof.get("models", []))
            except Exception:
                pass
        if not prof.get("new_url"):
            prof["new_url"] = prof.get("url", "")
        out[k] = prof
    return out


def get(key, custom_url=""):
    s = all_sites()
    prof = s.get(key) or s["gemini"]
    if prof["key"] == "custom" or (not prof.get("url") and custom_url):
        if custom_url:
            u = custom_url.strip()
            if not re.match(r"^[a-z]+://", u, re.I):
                u = "https://" + u
            prof["url"] = u
            prof["new_url"] = u
    return prof


def model_spec(site, text):
    """Doi chu ng dung chon/go o o Model thanh {label, match, param}. Chu tu go: dung lam tu khoa tim trong menu (va tham so URL neu trang ho tro)."""
    t = (text or "").strip()
    if not t or t.lower().startswith("mặc định"):
        return {"label": DEFAULT_MODEL, "match": "", "param": ""}
    for m in site.get("models", []):
        if m["label"].strip().lower() == t.lower():
            return m
    parts = [re.escape(p) for p in re.split(r"[\s\-]+", t) if p]
    return {"label": t, "match": r"[\s\-]*".join(parts), "param": ""}      # chu tu go KHONG thanh tham so URL (URL sai thi trang am tham doi sang model khac): chon trong menu + xac nhan


def model_labels(site):
    return [m["label"] for m in site.get("models", [])]


def ensure_user_file():
    """Tao sites.json mau (neu chua co) de nguoi dung sua; tra ve duong dan."""
    if not os.path.exists(store.SITES):
        sample = {
            "_huong_dan": "Chi can ghi muc muon doi. Vi du doi o nhap cua ChatGPT: {\"chatgpt\": {\"input\": [\"#prompt-textarea\"]}}. Them trang moi: dat khoa moi voi name, url, input, resp...",
            "_vidu_trang_moi": {"name": "Trang AI cua toi", "url": "https://example.com/chat", "guest": True, "input": ["textarea"], "resp": [".answer"], "stop": [".stop-btn"]},
        }
        store._atomic_write(store.SITES, json.dumps(sample, ensure_ascii=False, indent=2))
    return store.SITES
