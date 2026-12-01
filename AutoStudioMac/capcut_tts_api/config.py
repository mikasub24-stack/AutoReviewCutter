"""
CapCut TTS API Configuration & Defaults.
"""

DEFAULT_BASE_URL = "https://editor-api-sg.capcutapi.com"
BASE_URL = DEFAULT_BASE_URL                   # giu de tuong thich; dung base_url() de lay dia chi dang co hieu luc

import re as _re
_HOST_RE = _re.compile(r"^https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*\.capcutapi\.com$")
_override = ""


def parse_host(text):
    """Chuoi nguoi dung go ('editor-api-vn.capcutapi.com' hoac 'https://...') -> 'https://host' hop le, hoac '' neu khong hop le.
    CHI nhan may chu *.capcutapi.com qua https, khong duong dan: de mot dong go nham khong lam gui ma thiet bi toi trang la."""
    t = (text or "").strip().strip("\ufeff").split("\n")[0].strip().rstrip("/").lower()
    if t and "://" not in t:
        t = "https://" + t
    return t if _HOST_RE.match(t) else ""


def set_base_url(text):
    """Dat may chu thay cho mac dinh (rong = ve mac dinh). Tra ve dia chi dang co hieu luc."""
    global _override
    _override = parse_host(text) if (text or "").strip() else ""
    return base_url()


def base_url():
    return _override or DEFAULT_BASE_URL
VOD_REGION = "sdwdmwlll"
VOD_SERVICE = "vod"

DEFAULT_DEVICE = {
    "aid": "359289",
    "app_name": "CapCut",
    "appvr": "8.7.0",
    "version_name": "8.7.0",
    "version_code": "8.7.0",
    "channel": "capcutpc_google",
    "device_platform": "mac",
    "device_type": "MacBookPro17,4",
    "device_brand": "MacBookPro17,4",
    "os_version": "15.7.4",
    "device_id": "76471456455646328721",
    "iid": "76471456455646328721",
    "region": "VN",
    "loc": "VN",
    "lan": "vi-VN",
    "pf": "3",
    "tdid": "76471456455646328721",
}

TTS_SIGN_PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAmTd34Lw4b7IuldSXh/zY
CMla+ITdGG5TeWz6ad+OySd4r+IrY45AoqrYUxhQ2dl+7z+i7r/5vEa8rr39BYfB
8AGMQLmZA8HmgpWBsqrn/V6daUALkKnkLb70Fn32CJigIuGXAYqxUdGuI340aC+0
v5Es3puJsHyzf01/AelE4Cdc6bZhQrASJLBh8R3BQToYClmDVSDUQk28o8sl/guA
Z4n303Vj+6Siv1HayPCdV6kpVVnMBAG4+umUbwGmn132N3fgpzLarFF3XyWmS1zh
D/J07iM/rP8GDO9IskHNHd2phrO0G6KzrcFAnTBHjVv+hCBEfzN/no3FNA9AuC36
mwIDAQAB
-----END PUBLIC KEY-----"""
