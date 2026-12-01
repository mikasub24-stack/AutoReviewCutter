@echo off
rem Can Python 3.11 hoac 3.12 (rapidocr-onnxruntime chua ho tro 3.13)
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
rem Thu vien AI cua tab SmartCut (tuy chon; lan dau cai khoang vai tram MB). Cai khong duoc thi bo qua.
python -m pip install -q -r requirements-ai.txt || echo [Canh bao] Khong cai duoc thu vien AI cua SmartCut - che do cat theo loi review se bao thieu thu vien.
rem ffmpeg: co san (canh chuong trinh / ~\AutoStudioData\tools / PATH) thi KHONG tai; chua co thi tai 1 lan, dung chung
python tools.py
python app.py
if errorlevel 1 pause
