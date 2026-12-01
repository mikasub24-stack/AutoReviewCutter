# -*- coding: utf-8 -*-
"""Tien trinh con: chay  <chuong trinh> --hub-task <khoa goi> <tep tien do>  ->  tai MOT goi, ghi tien do ra tep (moi dong 1 JSON), thoat voi ma:
   0 xong · 2 loi (dong {"err": ...}) · 3 bi dung.   Tab cha doc tep tien do va co the kill tien trinh nay de dung GIUA CHUNG (tai mo hinh AI lon).
Ghi ra TEP chu khong ra stdout: ban dong goi khong co cua so console nen stdout co the khong ton tai."""
import sys, json, traceback


def main(argv):
    i = argv.index("--hub-task")
    key, path = argv[i + 1], argv[i + 2]
    out = open(path, "a", encoding="utf-8", buffering=1)

    def emit(o):
        try:
            out.write(json.dumps(o, ensure_ascii=False) + "\n")
            out.flush()
        except Exception:
            pass
    from datahub import packs
    ctx = packs.Ctx(progress=lambda pct, text="": emit({"p": round(float(pct), 1), "t": text}), log=lambda t: emit({"l": str(t)}))
    try:
        pk = next((p for p in packs.make_packs() if p.key == key), None)
        if pk is None:
            emit({"err": "Không biết gói «%s»." % key})
            return 2
        pk.install(ctx)
        emit({"ok": 1})
        return 0
    except packs.Stopped:
        return 3
    except packs.PackError as e:
        emit({"err": str(e)})
        return 2
    except BaseException:
        emit({"err": traceback.format_exc()[-1500:]})
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
