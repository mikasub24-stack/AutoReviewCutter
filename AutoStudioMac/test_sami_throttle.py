# -*- coding: utf-8 -*-
"""Gia lap may chu SAMI co gioi han so yeu cau moi giay (ExceededQPSQuota) + ngat ket noi khi qua nhieu yeu cau cung luc (50700000).
So sanh: che do CO DINH (2.5.62) lam sot hang loat, che do tu ha luong + nghi + gui lai (2.5.63) doc du.   Chay:  python test_sami_throttle.py [engine_module] [so_cau] [QPS]"""
import os, sys, time, types, threading, tempfile, collections, importlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


class Sim:
    def __init__(self, qps, latency=0.15, max_conn=400):
        self.qps, self.lat, self.max_conn = qps, latency, max_conn
        self.lock, self.hist, self.live = threading.Lock(), collections.deque(), 0
        self.ok = self.qps_rej = self.conn_rej = 0


def make_fake(sim):
    S = types.ModuleType("fake_sami")
    class SamiError(Exception): pass
    class SamiDown(SamiError): pass
    class SamiAuth(SamiError): pass
    class Cancelled(SamiError): pass
    class SamiRejected(SamiError):
        def __init__(self, code, text):
            super().__init__("SAMI báo lỗi: %s %s" % (code, text)); self.code, self.text = code, text
    S.SamiError, S.SamiDown, S.SamiAuth, S.Cancelled, S.SamiRejected = SamiError, SamiDown, SamiAuth, Cancelled, SamiRejected

    def synthesize(text, voice, rate, tok, key, ws_url=None, timeout=0, cancel=None):
        now = time.time()
        with sim.lock:
            while sim.hist and now - sim.hist[0] > 1.0:
                sim.hist.popleft()
            over = len(sim.hist) >= sim.qps
            sim.hist.append(now)                      # MOI yeu cau (ke ca bi tu choi) deu tinh vao han muc: ban dap thi khong cau nao qua duoc, giong log that (5000+ loi lien tiep)
            if sim.live >= sim.max_conn:
                sim.conn_rej += 1
                raise SamiRejected(50700000, "rpc error: code = 2 desc = { reset_reason: connection failure }")
            if over:
                sim.qps_rej += 1
                raise SamiRejected(40200011, "ExceededQPSQuota")
            sim.live += 1
        try:
            time.sleep(sim.lat)
            with sim.lock:
                sim.ok += 1
            return b"ID3" + bytes(600)
        finally:
            with sim.lock:
                sim.live -= 1
    S.synthesize = synthesize
    return S


def run(modname, n, qps, auto):
    eng = importlib.import_module(modname)
    tmp = tempfile.mkdtemp()
    eng.CACHE = os.path.join(tmp, "cache"); eng.DATA = tmp
    sim = Sim(qps, latency=float(os.environ.get('SIM_LAT', '0.15')))
    S = make_fake(sim)
    eng._sami_mod = lambda: S
    eng.Engine.SAMI_AUTO = auto
    eng.Engine._sami_cool_until = 0.0; eng.Engine._sami_fail = 0
    for a, v in (("_thr_level", 0), ("_thr_next", 0.0), ("_thr_ok", 0), ("_thr_events", 0)):
        if hasattr(eng.Engine, a): setattr(eng.Engine, a, v)
    e = eng.Engine.__new__(eng.Engine)
    e.cancel = lambda: False; e._tl = threading.local(); e.retries = 3; e.last_raw = ""; e.timeout = 5
    e.gate = e._gate_common = eng.Gate(12, 3, 48); e.bgate = eng.Gate(4, 2, 12); e.bsize = 20
    e.sami_on, e.sami_ws, e.sami_api, e.mode = True, None, None, "sami"
    e._flock, e._inflight, e.info = threading.Lock(), {}, {}
    e._require_voice = lambda v: None
    e._sami_token = lambda bad=None: ("t", "k")
    e.sami_usable = lambda: True; e._sami_skip = lambda v: False; e.common_viable = lambda: False
    texts = ["Cau so %d de thu doc giong" % i for i in range(n)]
    t0 = time.time()
    res = e.synth_many(texts, "vi_female_huong")
    dt = time.time() - t0
    bad = sum(1 for v in res.values() if isinstance(v, Exception))
    return dict(mod=modname, auto=auto, n=n, bad=bad, sec=round(dt, 1), ok_calls=sim.ok, qps_rej=sim.qps_rej, conn_rej=sim.conn_rej, thr_events=getattr(eng.Engine, '_thr_events', 0), gate_cur=int(eng.Engine._sami_gate.cur), peak=eng.Engine._sami_gate.peak)


if __name__ == "__main__":
    mod = sys.argv[1] if len(sys.argv) > 1 else "engine"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    qps = int(sys.argv[3]) if len(sys.argv) > 3 else 80
    auto = (sys.argv[4] != "0") if len(sys.argv) > 4 else True
    print(run(mod, n, qps, auto))


def run_blocked():
    """May chu tu choi MOI yeu cau (bi chan het): phai bao loi co chu giai thich sau khi het luot gui lai, KHONG treo mai."""
    eng = importlib.import_module("engine")
    eng.Engine.THR_SECS, eng.Engine.THR_FREE = 2.0, 3
    eng.Engine._THR_CD = (0.2, 0.3, 0.4, 0.5, 0.6)
    eng.Engine._thr_level = 0; eng.Engine._thr_next = 0.0; eng.Engine._sami_cool_until = 0.0
    tmp = tempfile.mkdtemp(); eng.CACHE = os.path.join(tmp, "cache"); eng.DATA = tmp
    sim = Sim(qps=0); S = make_fake(sim); eng._sami_mod = lambda: S
    eng.Engine.SAMI_AUTO = True
    e = eng.Engine.__new__(eng.Engine)
    e.cancel = lambda: False; e._tl = threading.local(); e.retries = 3; e.last_raw = ""; e.timeout = 5
    e.gate = e._gate_common = eng.Gate(12, 3, 48); e.bgate = eng.Gate(4, 2, 12); e.bsize = 20
    e.sami_on, e.sami_ws, e.sami_api, e.mode = True, None, None, "sami"
    e._flock, e._inflight, e.info = threading.Lock(), {}, {}
    e._require_voice = lambda v: None; e._sami_token = lambda bad=None: ("t", "k")
    e.sami_usable = lambda: True; e._sami_skip = lambda v: False; e.common_viable = lambda: False
    t0 = time.time()
    try:
        e.synth_many(["cau %d" % i for i in range(12)], "vi_female_huong")
        return dict(raised=False, sec=round(time.time() - t0, 1))
    except Exception as ex:
        return dict(raised=True, sec=round(time.time() - t0, 1), msg=str(ex)[:160], has_hint="đợi 1–2 phút" in str(ex))
