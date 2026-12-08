"""Resolve the selected font file for the rounded subtitle preview and export."""
import os
import re
from functools import lru_cache
from pathlib import Path

def font_token(family,bundled):
    return "@"+family if family in bundled else system_font(family)


@lru_cache(maxsize=128)
def system_font(family):
    if os.name!="nt":return ""
    import winreg
    target=family.casefold()
    key=r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
    roots=(winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER)
    home=Path(os.environ.get("LOCALAPPDATA",""))/"Microsoft"/"Windows"/"Fonts"
    system=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
    for hive in roots:
        try:
            with winreg.OpenKey(hive,key) as fontkey:
                for i in range(winreg.QueryInfoKey(fontkey)[1]):
                    name,value,_=winreg.EnumValue(fontkey,i)
                    if target not in (n.strip().casefold() for n in re.sub(r"\s*\([^()]+\)\s*$","",name).split(" & ")):continue
                    item=Path(str(value))
                    f=item if item.is_absolute() else (home if hive==winreg.HKEY_CURRENT_USER else system)/item
                    if f.is_file() and f.suffix.lower() in (".ttf",".otf"):return str(f)
        except OSError:
            continue
    return ""


