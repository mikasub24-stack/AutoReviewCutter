# -*- coding: utf-8 -*-
"""onnxruntime-directml / onnxruntime-gpu: tu ORT 1.9, InferenceSession KHONG truyen `providers` se bao loi neu ban build co hon 1 provider
("This ORT build has ['DmlExecutionProvider', 'CPUExecutionProvider'] enabled. Since ORT 1.9, you are required to explicitly set the providers parameter").
Thu vien khac (RapidOCR, fastembed, ...) co noi khong truyen providers -> ep mac dinh CPU cho cac cho do; noi nao tu truyen providers (CLIP GPU cua SmartCut) thi giu nguyen.
Ban onnxruntime chi co CPU: khong lam gi. Goi install() TRUOC khi import thu vien dung onnxruntime."""


def install():
    try:
        import onnxruntime as ort
    except Exception:
        return False
    try:
        if getattr(ort, "_as_cpu_default", False):
            return True
        if len(ort.get_available_providers()) <= 1:
            ort._as_cpu_default = True
            return True
        base = ort.InferenceSession

        class InferenceSession(base):
            def __init__(self, path_or_bytes, sess_options=None, providers=None, provider_options=None, **kw):
                if not providers:
                    providers, provider_options = ["CPUExecutionProvider"], None
                super().__init__(path_or_bytes, sess_options=sess_options, providers=providers, provider_options=provider_options, **kw)

        ort.InferenceSession = InferenceSession
        ort._as_cpu_default = True
        return True
    except Exception:
        return False
