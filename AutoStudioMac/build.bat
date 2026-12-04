@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Build Auto Studio (PyInstaller)
rem ================================================================================================
rem BUILD: dong goi bang PyInstaller (vai phut). Da bo Nuitka (15-40 phut).
rem Luu y: PyInstaller khong giau ma nguon nhu Nuitka (trong thu muc phat hanh co bytecode Python). Gui cho khach bang Setup.exe.
rem Ket qua: dist\<AppSlug>\<AppSlug>.exe + zip cap nhat + Setup.exe (neu co Inno Setup 6).
rem Chi muon thu tinh nang ngay, khong dong goi: chay run_dev.bat.
rem LUU Y TRUNG THUC: dong goi PyInstaller cua Auto Studio chua duoc thu tren Windows that. Tu kiem tra o cuoi se cho biet thieu gi.
rem ================================================================================================
where python >nul 2>nul || (echo Chua cai Python 3.11 hoac 3.12. Tai https://www.python.org/downloads/ roi tick "Add to PATH". & pause & exit /b 1)
set PY313=0
for /f "delims=" %%i in ('python -c "import sys;print(1 if sys.version_info>=(3,13) else 0)"') do set PY313=%%i
if "%PY313%"=="1" (echo Python 3.13 chua dung duoc voi rapidocr-onnxruntime. Hay dung Python 3.12. & pause & exit /b 1)
set APPSLUG=
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.SLUG)"') do set APPSLUG=%%i
if "%APPSLUG%"=="" (echo Khong doc duoc appinfo.py - giai nen DU ca thu muc roi chay lai. & pause & exit /b 1)
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.NAME)"') do set APPNAME=%%i
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.VERSION)"') do set APPVER=%%i
title Build %APPNAME% %APPVER%
echo ============================================================
echo  %APPNAME% %APPVER%  -  BUILD ^(PyInstaller^)
echo ============================================================
python -m pip install --upgrade pip
python preflight.py --free-cv2
if errorlevel 1 goto cv2busy
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto pipfail
goto pipok
:cv2busy
echo.
echo [DUNG] Dong cac chuong trinh dang giu file OpenCV ^(Task Manager: python.exe / pythonw.exe^) roi chay lai build.bat.
pause
exit /b 1
:pipfail
echo.
echo [LOI] Cai thu vien bi loi. Neu thay 'Access is denied ... cv2.pyd': dong run_dev.bat / cua so python khac roi chay lai.
pause
exit /b 1
:pipok
python -m pip install -r requirements-ai.txt || echo [Canh bao] Khong cai duoc thu vien AI cua SmartCut: tab SmartCut van chay nhung che do cat theo loi review se bao thieu thu vien.
set EXTRA_PI=
python -c "import faster_whisper" >nul 2>nul && set "EXTRA_PI=%EXTRA_PI% --collect-all faster_whisper --collect-all ctranslate2 --collect-all av --collect-all huggingface_hub --collect-all tokenizers"
python -c "import fastembed" >nul 2>nul && set "EXTRA_PI=%EXTRA_PI% --collect-all fastembed"
python -m pip install -U "yt-dlp[default]" || echo [Canh bao] Khong cap nhat duoc yt-dlp - dung ban dang co.
python -c "import yt_dlp" >nul 2>nul && set "EXTRA_PI=%EXTRA_PI% --collect-submodules yt_dlp"
python -c "import yt_dlp_ejs" >nul 2>nul && set "EXTRA_PI=%EXTRA_PI% --collect-all yt_dlp_ejs"
python -c "import Cryptodome" >nul 2>nul && set "EXTRA_PI=%EXTRA_PI% --collect-all Cryptodome"
python -m pip install -U "edge-tts>=7.0.0" || echo [Canh bao] Khong cap nhat duoc edge-tts - dung ban dang co.
python -c "import edge_tts" >nul 2>nul && set "EXTRA_PI=%EXTRA_PI% --collect-all edge_tts --collect-all certifi"
rem GPU cho phan 'hieu hinh anh' cua SmartCut (CLIP): thay onnxruntime ban CPU bang onnxruntime-directml - chay tren moi card DX12 (NVIDIA / AMD / Intel), khong can CUDA. Loi thi quay lai ban CPU, tool van chay.
python -m pip uninstall -y onnxruntime onnxruntime-directml onnxruntime-gpu >nul 2>nul
python -m pip install onnxruntime-directml && echo [OK] onnxruntime-directml: hieu hinh anh chay GPU || (python -m pip install onnxruntime & echo [Canh bao] Khong cai duoc onnxruntime-directml: phan hieu hinh anh se chay CPU.)
python preflight.py --fix-opencv
if errorlevel 1 goto notready
goto ready
:notready
echo.
echo [DUNG] Chua san sang build. Sua cac dong [LOI] o tren roi chay lai build.bat.
pause
exit /b 1
:ready
rem Tu kiem tra TU MA NGUON truoc khi dong goi ^(vai chuc giay^). Bo qua: set SKIP_PRESELFTEST=1
if "%SKIP_PRESELFTEST%"=="1" goto preselfdone
echo.
echo Dang tu kiem tra tu ma nguon - mo cua so thu vai giay...
if exist selftest.txt del /q selftest.txt >nul 2>nul
python app.py --selftest
set RC0=%errorlevel%
del /q selftest.txt >nul 2>nul
if not "%RC0%"=="0" goto preselffail
echo [OK] Tu kiem tra tu ma nguon dat - bat dau dong goi.
goto preselfdone
:preselffail
echo.
echo [DUNG] Tu kiem tra tu ma nguon BAO LOI. Xem cac dong LOI o tren. Neu day chi la loi cua cach chay tu ma nguon: set SKIP_PRESELFTEST=1 roi chay lai.
pause
exit /b 1
:preselfdone
for /f "delims=" %%i in ('python -c "import os,pymediainfo;print(os.path.dirname(pymediainfo.__file__))"') do set PMI=%%i
if exist build_pi rmdir /s /q build_pi
if exist dist_pi rmdir /s /q dist_pi
if exist %APPSLUG%.spec del /q %APPSLUG%.spec
echo.
echo ===== Dong goi bang PyInstaller - vai phut =====
python -m PyInstaller --noconfirm --clean --noconsole --exclude-module backports.zstd --icon autostudio.ico --distpath dist_pi --workpath build_pi --name %APPSLUG% ^
  --collect-all pycapcut --collect-all pymediainfo --collect-all rapidocr_onnxruntime --collect-all onnxruntime --collect-all playwright ^
  --collect-submodules capcut_tts_api --collect-submodules subvoice --collect-submodules smartcut --collect-submodules ninhdon ^
  --collect-submodules datahub --collect-submodules selfupdate --collect-submodules ytdl ^
  --add-data "ninhdon/ref;ninhdon/ref" --add-data "edit_assets;edit_assets" ^
  --hidden-import cv2 --hidden-import yaml --hidden-import shapely --hidden-import pyclipper ^
  %EXTRA_PI% ^
  app.py
if errorlevel 1 goto pifail
if not exist dist_pi\%APPSLUG%\%APPSLUG%.exe goto pifail
if not exist dist mkdir dist
if exist dist\%APPSLUG% rmdir /s /q dist\%APPSLUG%
move dist_pi\%APPSLUG% dist\%APPSLUG% >nul
if exist build_pi rmdir /s /q build_pi
if exist dist_pi rmdir /s /q dist_pi
if exist %APPSLUG%.spec del /q %APPSLUG%.spec
if not exist "dist\%APPSLUG%\pymediainfo\MediaInfo.dll" if not exist "dist\%APPSLUG%\_internal\pymediainfo\MediaInfo.dll" echo [CANH BAO] Khong thay MediaInfo.dll trong ban dong goi - chen audio vao project CapCut co the loi.
copy /y Voice.json dist\%APPSLUG%\ >nul
copy /y device.json.example dist\%APPSLUG%\ >nul
copy /y autostudio.ico dist\%APPSLUG%\ >nul
copy /y NOTICE.txt dist\%APPSLUG%\ >nul
copy /y README.txt dist\%APPSLUG%\ >nul
echo.
echo Dang tu kiem tra ban build (mo cua so thu trong vai giay)...
start "" /wait "dist\%APPSLUG%\%APPSLUG%.exe" --selftest
set RC=%errorlevel%
if exist "dist\%APPSLUG%\selftest.txt" type "dist\%APPSLUG%\selftest.txt"
if not "%RC%"=="0" (
  echo.
  echo [CANH BAO] Tu kiem tra BAO LOI o ban dong goi ^(PyInstaller chua duoc thu tren Windows that^). Van tao zip + Setup de ban chay thu.
  echo            Gui cho minh cac dong LOI o tren ^(hoac dist\%APPSLUG%\selftest.txt^) de sua.
) else (
  del /q "dist\%APPSLUG%\selftest.txt" >nul 2>nul
)
rem DONG GOI 1: zip cho CAP NHAT TU DONG (app tai zip nay, giai nen vao thu muc rieng canh ban dang dung, giu / xoa ban cu tuy nguoi dung). Luon tao.
set ZIPF=dist\%APPSLUG%_v%APPVER%.zip
if exist "%ZIPF%" del /q "%ZIPF%"
echo.
echo Dang nen zip cap nhat - vai chuc giay den vai phut...
python make_zip.py "dist\%APPSLUG%" "%ZIPF%"
if errorlevel 1 echo [CANH BAO] Khong tao duoc zip cap nhat.
rem DONG GOI 2: Setup.exe cho NGUOI CAI LAN DAU - cai nhu app binh thuong va tu tai du lieu. Can Inno Setup 6, khong co thi bo qua.
set ISCC=
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe") do if exist %%P set "ISCC=%%~P"
set SETUP=dist\%APPSLUG%_Setup_%APPVER%.exe
set HAVESETUP=
if not defined ISCC goto nosetup
if exist "%SETUP%" del /q "%SETUP%"
echo.
echo Dang tao trinh cai dat bang Inno Setup - vai chuc giay den vai phut...
"%ISCC%" /Qp "/DAppVer=%APPVER%" "/DAppName=%APPNAME%" "/DAppSlug=%APPSLUG%" installer.iss
if errorlevel 1 goto nosetup
if not exist "%SETUP%" goto nosetup
set HAVESETUP=1
goto packed
:nosetup
echo.
echo [CANH BAO] Chua tao duoc Setup.exe: may chua cai Inno Setup 6, hoac Inno bao loi o tren. Van co tep zip de cap nhat.
echo            Cai Inno Setup 6 - mien phi: https://jrsoftware.org/isdl.php  roi chay tao_setup.bat (chi tao lai Setup.exe, khong build lai chuong trinh).
:packed
if exist "%ZIPF%" python make_update.py "%ZIPF%"
echo.
echo XONG.
echo   Chay thu : dist\%APPSLUG%\%APPSLUG%.exe
if defined HAVESETUP echo   NGUOI MOI cai lan dau: gui tep  %SETUP%  - mo ra, bam Cai dat, tu tai du lieu, xong la dung. CHI gui tep nay, KHONG gui ma nguon.
if exist "%ZIPF%" echo   CAP NHAT cho nguoi dang dung: dat CA HAI tep  %ZIPF%  va  dist\update.json  len cung 1 cho tren mang, vi du 2 tep dinh kem cua 1 Release GitHub.
echo     Ghi dia chi https://... cua update.json vao UPDATE_URL trong appinfo.py, 1 lan, TRUOC khi build ban dau tien - xem README.
pause

exit /b 0
:pifail
echo.
echo [LOI] PyInstaller khong tao duoc dist_pi\%APPSLUG%\%APPSLUG%.exe. Xem thong bao phia tren.
echo       Neu bao thieu module: gui cho minh dong loi do.
pause
exit /b 1

