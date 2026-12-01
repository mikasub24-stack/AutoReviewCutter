# -*- coding: utf-8 -*-
"""Dich qua API: Gemini (Google AI Studio), kieu OpenAI (OpenAI, OpenRouter, DeepSeek, Groq, Ollama/LM Studio cuc bo...), Anthropic (Claude).
Co thu lai tu dong khi bi gioi han toc do / loi may chu, lay danh sach model, thu ket noi."""
import os, queue, re, threading, time

from . import store
from .store import Cancelled, Fatal

# khoa -> thong tin. 'models' chi la goi y; bam 'Lay danh sach' de lay danh sach that tu nha cung cap.
PROFILES = [
    {"key": "gemini", "name": "Gemini API (Google AI Studio)", "kind": "gemini", "base_url": "https://generativelanguage.googleapis.com",
     "env": ["GEMINI_API_KEY", "GOOGLE_API_KEY"], "models": ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro"],
     "help": "Lấy key miễn phí tại aistudio.google.com/apikey"},
    {"key": "openai", "name": "OpenAI (ChatGPT API)", "kind": "openai", "base_url": "https://api.openai.com/v1",
     "env": ["OPENAI_API_KEY"], "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"], "help": "Key tại platform.openai.com/api-keys"},
    {"key": "anthropic", "name": "Anthropic (Claude API)", "kind": "anthropic", "base_url": "https://api.anthropic.com",
     "env": ["ANTHROPIC_API_KEY"], "models": ["claude-haiku-4-5-20251001", "claude-sonnet-5-5", "claude-opus-5-5"], "help": "Key tại console.anthropic.com"},
    {"key": "openrouter", "name": "OpenRouter (nhiều model)", "kind": "openai", "base_url": "https://openrouter.ai/api/v1",
     "env": ["OPENROUTER_API_KEY"], "models": ["google/gemini-2.5-flash", "anthropic/claude-sonnet-4.5", "openai/gpt-4o-mini"], "help": "Key tại openrouter.ai/keys"},
    {"key": "deepseek", "name": "DeepSeek API", "kind": "openai", "base_url": "https://api.deepseek.com/v1",
     "env": ["DEEPSEEK_API_KEY"], "models": ["deepseek-chat", "deepseek-reasoner"], "help": "Key tại platform.deepseek.com"},
    {"key": "groq", "name": "Groq", "kind": "openai", "base_url": "https://api.groq.com/openai/v1",
     "env": ["GROQ_API_KEY"], "models": [], "help": "Key tại console.groq.com"},
    {"key": "ollama", "name": "Ollama / LM Studio (chạy trên máy bạn)", "kind": "openai", "base_url": "http://localhost:11434/v1",
     "env": [], "models": [], "help": "Không cần key; Ollama: http://localhost:11434/v1 — LM Studio: http://localhost:1234/v1"},
    {"key": "custom", "name": "Khác (tương thích OpenAI)", "kind": "openai", "base_url": "",
     "env": [], "models": [], "help": "Nhập địa chỉ gốc API (vd https://api.xxx.com/v1) và key"},
]
BY_KEY = {p["key"]: p for p in PROFILES}
RETRY_CODES = (408, 409, 425, 429, 500, 502, 503, 504, 529)

CONTEXT_GEMINI_SAFETY = [{"category": c, "threshold": "BLOCK_NONE"} for c in
                         ("HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH", "HARM_CATEGORY_SEXUALLY_EXPLICIT", "HARM_CATEGORY_DANGEROUS_CONTENT")]


class ApiError(RuntimeError):
    pass


class Reply(str):
    """Van ban tra loi; truncated=True neu bi cat vi het gioi han token (khoi cuoi khong tin duoc)."""
    truncated = False


def profile(key):
    return BY_KEY.get(key) or BY_KEY["gemini"]


def resolve(key, saved):
    """Gop gia tri da luu cua nguoi dung voi mac dinh + bien moi truong -> dict(key, base_url, model)."""
    p = profile(key)
    saved = saved or {}
    k = (saved.get("key") or "").strip()
    if not k:
        for e in p["env"]:
            if os.environ.get(e):
                k = os.environ[e].strip()
                break
    return {"key": k, "base_url": (saved.get("base_url") or p["base_url"]).strip().rstrip("/"),
            "model": (saved.get("model") or (p["models"][0] if p["models"] else "")).strip()}


def _msg(resp):
    try:
        j = resp.json()
        e = j.get("error", j) if isinstance(j, dict) else j
        if isinstance(e, dict):
            return str(e.get("message") or e.get("status") or e)[:400]
        return str(e)[:400]
    except Exception:
        return (resp.text or "")[:300]


class Client:
    def __init__(self, pkey, key, base_url, model, temperature="", max_tokens=16000, timeout=420, log=print, cancel=None, delay=0):
        p = profile(pkey)
        self.kind, self.pkey, self.name = p["kind"], p["key"], p["name"]
        self.keys = [k for k in re.split(r"[,;\s]+", key or "") if k]          # nhieu key (cach nhau dau , ; hoac xuong dong): xoay vong, key het han muc/sai thi bo qua
        self.key = self.keys[0] if self.keys else ""
        self._ki, self._bad = 0, set()
        self.delay = max(0.0, float(delay or 0))
        self._last, self._dl = 0.0, threading.Lock()
        self.base, self.model = (base_url or p["base_url"]).strip().rstrip("/"), (model or "").strip()
        try:
            self.temperature = float(str(temperature).replace(",", ".")) if str(temperature).strip() != "" else None
        except Exception:
            self.temperature = None
        self.max_tokens = int(max_tokens or 0) or 16000
        self.timeout = max(30, int(timeout or 420))
        self.log, self.cancel = log, cancel or threading.Event()
        self.tok_param = "max_completion_tokens" if "api.openai.com" in self.base else "max_tokens"
        self.send_temp = True

    # ------------------------------------------------------------------ http
    def _cur_key(self):
        live = [k for k in self.keys if k not in self._bad]
        if not live:
            return self.key
        k = live[self._ki % len(live)]
        self.key = k
        return k

    def _rotate(self):
        self._ki += 1

    def _throttle(self):
        """Giua 2 lan bat dau gui yeu cau phai cach nhau it nhat 'delay' giay (tranh bi gioi han toc do)."""
        if self.delay <= 0:
            return
        with self._dl:
            end = self._last + self.delay
            while time.time() < end:
                if self.cancel.is_set():
                    raise Cancelled("Đã dừng")
                time.sleep(min(0.25, max(0.01, end - time.time())))
            self._last = time.time()

    def _req(self, method, url, headers_fn, json_body=None):
        import requests
        last, rotations = None, 0
        for attempt in range(5 + 2 * len(self.keys)):
            if self.cancel.is_set():
                raise Cancelled("Đã dừng")
            self._throttle()
            try:
                r = requests.request(method, url, headers=headers_fn(self._cur_key()), json=json_body, timeout=(20, self.timeout))
            except (requests.Timeout, requests.ConnectionError) as e:
                last = ApiError("Lỗi mạng: %s" % self._clean(str(e))[:150])
                wait = 3 * (2 ** min(attempt, 4))
            else:
                if r.status_code < 300:
                    return r
                m = _msg(r)
                if r.status_code in (401, 403):
                    live = [k for k in self.keys if k not in self._bad]
                    if len(live) > 1:
                        self._bad.add(self.key)
                        self.log("  API key ...%s bị từ chối — chuyển sang key khác" % self.key[-4:])
                        continue
                    raise Fatal("%s từ chối (mã %d): %s — kiểm tra lại API key / quyền truy cập." % (self.name, r.status_code, self._clean(m)))
                if r.status_code == 404:
                    raise Fatal("%s báo không tìm thấy (404): %s — kiểm tra lại tên model / địa chỉ API." % (self.name, self._clean(m)))
                if r.status_code == 400 and json_body is not None and self._adapt(m, json_body):
                    continue
                if r.status_code not in RETRY_CODES:
                    raise ApiError("%s lỗi %d: %s" % (self.name, r.status_code, self._clean(m)))
                last = ApiError("%s lỗi %d: %s" % (self.name, r.status_code, self._clean(m)))
                if r.status_code == 429 and len(self.keys) - len(self._bad) > 1 and rotations < len(self.keys):
                    rotations += 1                     # het han muc o key nay: thu key ke tiep ngay, khong cho
                    self._rotate()
                    self.log("  key ...%s hết hạn mức tạm thời — dùng key khác" % self.key[-4:])
                    continue
                try:
                    wait = min(90, float(r.headers.get("retry-after", "")))
                except Exception:
                    wait = min(60, 4 * (2 ** min(attempt, 4)))
                rotations = 0
            if attempt < 4 + 2 * len(self.keys):
                self.log("  %s — thử lại sau %ds…" % (str(last)[:120], wait))
                end = time.time() + wait
                while time.time() < end:
                    if self.cancel.is_set():
                        raise Cancelled("Đã dừng")
                    time.sleep(0.25)
        raise last or ApiError("%s không phản hồi" % self.name)

    def _clean(self, s):
        for k in self.keys or ([self.key] if self.key else []):
            s = s.replace(k, "***")
        return s

    def _adapt(self, msg, body):
        """Mot so model/may chu khong nhan tham so temperature hoac ten tham so token khac: tu doi roi thu lai."""
        low = msg.lower()
        if self.kind == "openai":
            if "temperature" in low and "temperature" in body:
                body.pop("temperature", None)
                self.send_temp = False
                return True
            if "max_completion_tokens" in low and "max_tokens" in body:
                body["max_completion_tokens"] = body.pop("max_tokens")
                self.tok_param = "max_completion_tokens"
                return True
            if "max_tokens" in low and "max_completion_tokens" in body and "unsupported" not in low.replace("max_completion_tokens", ""):
                body["max_tokens"] = body.pop("max_completion_tokens")
                self.tok_param = "max_tokens"
                return True
        for k in ("max_tokens", "max_completion_tokens"):
            v = body.get(k)
            if v and v > 8192 and ("token" in low and ("maximum" in low or "exceed" in low or "less than" in low or "at most" in low)):
                body[k] = 8192 if v > 8192 else 4096
                self.max_tokens = body[k]
                return True
        return False

    # ------------------------------------------------------------------ goi tung kieu
    def chat(self, text):
        if not self.model:
            raise Fatal("Chưa chọn model cho %s." % self.name)
        if self.kind == "gemini":
            return self._gemini(text)
        if self.kind == "anthropic":
            return self._anthropic(text)
        return self._openai(text)

    def _gemini(self, text):
        gen = {"maxOutputTokens": self.max_tokens}
        if self.temperature is not None:
            gen["temperature"] = self.temperature
        body = {"contents": [{"role": "user", "parts": [{"text": text}]}], "generationConfig": gen, "safetySettings": CONTEXT_GEMINI_SAFETY}
        model = self.model if self.model.startswith("models/") else "models/" + self.model
        j = self._req("POST", "%s/v1beta/%s:generateContent" % (self.base, model), lambda k: {"x-goog-api-key": k, "Content-Type": "application/json"}, body).json()
        cands = j.get("candidates") or []
        if not cands:
            fb = j.get("promptFeedback") or {}
            raise ApiError("Gemini không trả kết quả%s" % ((" (bị chặn: %s)" % fb.get("blockReason")) if fb.get("blockReason") else ""))
        c = cands[0]
        parts = (c.get("content") or {}).get("parts") or []
        out = Reply("".join(p.get("text", "") for p in parts if not p.get("thought")))
        fr = c.get("finishReason", "")
        if not out.strip():
            raise ApiError("Gemini trả về rỗng (lý do: %s)" % (fr or "không rõ"))
        out.truncated = fr == "MAX_TOKENS"
        return out

    def _openai(self, text):
        body = {"model": self.model, "messages": [{"role": "user", "content": text}], self.tok_param: self.max_tokens}
        if self.temperature is not None and self.send_temp:
            body["temperature"] = self.temperature
        def h(k):
            d = {"Content-Type": "application/json"}
            if k:
                d["Authorization"] = "Bearer " + k
            return d
        j = self._req("POST", self.base + "/chat/completions", h, body).json()
        ch = (j.get("choices") or [None])[0]
        if not ch:
            raise ApiError("%s không trả kết quả" % self.name)
        out = Reply(((ch.get("message") or {}).get("content")) or "")
        if not out.strip():
            raise ApiError("%s trả về rỗng (lý do: %s)" % (self.name, ch.get("finish_reason") or "không rõ"))
        out.truncated = ch.get("finish_reason") == "length"
        return out

    def _anthropic(self, text):
        body = {"model": self.model, "max_tokens": self.max_tokens, "messages": [{"role": "user", "content": text}]}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        j = self._req("POST", self.base + "/v1/messages", lambda k: {"x-api-key": k, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}, body).json()
        out = Reply("".join(b.get("text", "") for b in (j.get("content") or []) if b.get("type") == "text"))
        if not out.strip():
            raise ApiError("Claude trả về rỗng (lý do: %s)" % (j.get("stop_reason") or "không rõ"))
        out.truncated = j.get("stop_reason") == "max_tokens"
        return out

    # ------------------------------------------------------------------ tien ich
    def list_models(self):
        if self.kind == "gemini":
            names, tok = [], ""
            for _ in range(5):
                u = "%s/v1beta/models?pageSize=200%s" % (self.base, ("&pageToken=" + tok) if tok else "")
                j = self._req("GET", u, lambda k: {"x-goog-api-key": k}).json()
                for m in j.get("models", []):
                    if "generateContent" in (m.get("supportedGenerationMethods") or ["generateContent"]):
                        names.append(m.get("name", "").replace("models/", ""))
                tok = j.get("nextPageToken", "")
                if not tok:
                    break
            return sorted(set(n for n in names if n))
        if self.kind == "anthropic":
            j = self._req("GET", self.base + "/v1/models?limit=100", lambda k: {"x-api-key": k, "anthropic-version": "2023-06-01"}).json()
            return [m.get("id") for m in j.get("data", []) if m.get("id")]
        j = self._req("GET", self.base + "/models", lambda k: {"Authorization": "Bearer " + k} if k else {}).json()
        data = j.get("data", j.get("models", [])) if isinstance(j, dict) else j
        out = []
        for m in data or []:
            out.append(m.get("id") or m.get("name") or "" if isinstance(m, dict) else str(m))
        return sorted(set(x for x in out if x))

    def test(self):
        return str(self.chat("Trả lời đúng một từ: OK")).strip()[:80]

    # ------------------------------------------------------------------ nhieu yeu cau song song
    def start(self):
        if not self.keys and self.pkey != "ollama" and not re.match(r"^https?://(localhost|127\.)", self.base):
            raise Fatal("Chưa nhập API key cho %s." % self.name)

    def stop(self):
        pass

    def ask_many(self, texts, n_tabs=1, timeout=None, on_done=None, on_partial=None, weight=None):
        """Giong WebChat.ask_many: 'texts' co the duoc on_done them cau moi; chay toi da n_tabs yeu cau cung luc; tra ve {idx: ket_qua|Exception}."""
        n = max(1, min(int(n_tabs or 1), 16))
        results, res_q, stop = {}, queue.Queue(), threading.Event()
        lock, state = threading.Lock(), {"next": 0, "running": 0}

        def take():
            with lock:
                if state["next"] >= len(texts):
                    return None
                i = state["next"]
                state["next"] += 1
                state["running"] += 1
                return i

        def work():
            while not stop.is_set():
                i = take()
                if i is None:
                    time.sleep(0.2)
                    with lock:
                        if state["next"] >= len(texts) and state["running"] == 0:
                            return
                    continue
                try:
                    r = self.chat(texts[i])
                except Cancelled as e:
                    r = e
                except Exception as e:
                    r = e
                res_q.put((i, r))

        threads = [threading.Thread(target=work, daemon=True) for _ in range(n)]
        for t in threads:
            t.start()
        try:
            while True:
                if self.cancel.is_set():
                    raise Cancelled("Đã dừng")
                try:
                    i, r = res_q.get(timeout=0.3)
                except queue.Empty:
                    with lock:
                        if state["next"] >= len(texts) and state["running"] == 0 and res_q.empty():
                            break
                    continue
                try:
                    if isinstance(r, Cancelled):
                        raise r
                    if isinstance(r, Fatal):
                        if on_done:
                            on_done(i, r)
                        raise r
                    results[i] = r
                    if on_done:
                        on_done(i, r)
                finally:
                    with lock:                                  # chi tru sau on_done (on_done co the them cau moi vao danh sach)
                        state["running"] -= 1
        finally:
            stop.set()
        return results
