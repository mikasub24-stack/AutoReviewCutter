@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Build Auto Studio (Nuitka)
rem ================================================================================================
rem BUILD BAO VE bang NUITKA (15-40 phut, bien dich ra ma may - trong thu muc phat hanh khong con .py / bytecode).
rem Day la kich ban build.bat cu (Nuitka) cua Auto Studio, giu lai cho ban can giau ma nguon. Build nhanh / thu: build.bat (PyInstaller).
rem Ket qua giong build.bat: dist\<AppSlug>\<AppSlug>.exe + zip cap nhat + Setup.exe (neu co Inno Setup 6).
rem LUU Y TRUNG THUC: kich ban nay chay duoc tren Windows o cac ban cu, nhung CHUA chay thu voi ban hien tai (may soan code la Linux, khong bien dich ra exe Windows duoc).
rem Neu loi: chup cua so loi gui lai. Python 3.12 (khong dung 3.13).
rem ================================================================================================
where python >nul 2>nul || (echo Chua cai Python 3.11 hoac 3.12. Tai https://www.python.org/downloads/ roi tick "Add to PATH". & pause & exit /b 1)
set PY313=0
for /f "delims=" %%i in ('python -c "import sys;print(1 if sys.version_info>=(3,13) else 0)"') do set PY313=%%i
if "%PY313%"=="1" (echo Python 3.13 chua dung duoc voi rapidocr-onnxruntime. Hay dung Python 3.12. & pause & exit /b 1)
rem Ten + phien ban lay tu appinfo.py (doi ten / len ban chi sua 1 file do)
set APPSLUG=
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.SLUG)"') do set APPSLUG=%%i
if "%APPSLUG%"=="" (echo Khong doc duoc appinfo.py - giai nen DU ca thu muc roi chay lai. & pause & exit /b 1)
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.NAME)"') do set APPNAME=%%i
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.VERSION)"') do set APPVER=%%i
title Build BAO VE (Nuitka) %APPNAME% %APPVER%
echo ============================================================
echo  %APPNAME% %APPVER%  -  BUILD BAO VE
echo  Bien dich TOAN BO ma ra ma may (Nuitka): trong thu muc phat hanh
echo  khong con file .py cung nhu bytecode de nguoi khac lay.
echo ============================================================
echo Lan dau mat khoang 15-40 phut (dich ra C roi bien dich; Nuitka tu tai
echo trinh bien dich neu may chua co). Khuyen dung Python 3.12.
echo Cho nhanh hon: them thu muc nay va %%LOCALAPPDATA%%\Nuitka vao ngoai le Windows Defender (quet tung file tam lam build cham gap nhieu lan).
echo Chi muon THU tinh nang thi KHONG can build: chay run_dev.bat.
echo.
python -m pip install --upgrade pip
rem Co chuong trinh Python dang giu file OpenCV (cv2.pyd) -> pip bao 'Access is denied ... cv2.pyd' khi cai / go. Tim + hoi dong truoc khi cai.
python preflight.py --free-cv2
if errorlevel 1 (echo. & echo [DUNG] Dong cac chuong trinh giu file OpenCV roi chay lai build_nuitka.bat. & pause & exit /b 1)
python -m pip install -r requirements.txt nuitka ordered-set zstandard
if not errorlevel 1 goto pipok
echo.
echo [!] Cai thu vien bi loi. Neu thay 'Access is denied ... cv2.pyd': con chuong trinh dang giu file OpenCV (Auto Studio chay bang run_dev.bat, cua so python khac, trinh soan thao dang chay code).
echo     Dang tim chuong trinh giu file va thu lai mot lan...
python preflight.py --free-cv2
if errorlevel 1 (echo. & echo [DUNG] Dong cac chuong trinh giu file OpenCV ^(Task Manager: python.exe / pythonw.exe^) roi chay lai build_nuitka.bat. & pause & exit /b 1)
python -m pip install -r requirements.txt nuitka ordered-set zstandard || (echo Loi cai thu vien & pause & exit /b 1)
:pipok
rem Kiem tra + chuan hoa OpenCV (chi 1 ban 4.x headless; rapidocr keo theo opencv-python 5.x de len nhau -> thieu DLL ffmpeg -> Nuitka loi 'opencv_videoio_ffmpeg500_64.dll') + kiem tra toan bo thu vien truoc khi mat 30 phut bien dich
rem Thu vien AI cua tab SmartCut (nghe giong + hieu y) - TUY CHON: cai khong duoc thi van build, chi mat che do "Cat theo loi review"
python -m pip install -r requirements-ai.txt || echo [Canh bao] Khong cai duoc thu vien AI cua SmartCut: tab SmartCut van chay nhung che do cat theo loi review se bao thieu thu vien.
set EXTRA=
python -c "import faster_whisper" >nul 2>nul && (set "EXTRA=%EXTRA% --include-package=faster_whisper --include-package-data=faster_whisper --include-package=ctranslate2 --include-package-data=ctranslate2 --include-package=av --include-package=huggingface_hub --include-package=tokenizers" & echo [OK] faster-whisper) || echo [CHUA CO] faster-whisper
python -c "import fastembed" >nul 2>nul && (set "EXTRA=%EXTRA% --include-package=fastembed --include-package-data=fastembed" & echo [OK] fastembed) || echo [CHUA CO] fastembed
rem yt-dlp (tab Tai video): LUON len ban moi nhat truoc khi build (YouTube doi co che thuong xuyen); bien dich cung vao exe.
rem KHONG bien dich yt_dlp.extractor.lazy_extractors: file C cua no khong lo (cc1.exe an hang GB RAM, 45 phut roi 'out of memory' tren may 2.0.3). yt-dlp tu quay ve danh sach trang thuong, ket qua khong doi.
python -m pip install -U "yt-dlp[default]" || echo [Canh bao] Khong cap nhat duoc yt-dlp - dung ban dang co.
python -c "import yt_dlp" >nul 2>nul && (set "EXTRA=%EXTRA% --include-package=yt_dlp --nofollow-import-to=yt_dlp.__pyinstaller --nofollow-import-to=yt_dlp.extractor.lazy_extractors" & echo [OK] yt-dlp) || echo [CHUA CO] yt-dlp - tab Tai video se bao thieu thu vien
python -c "import yt_dlp_ejs" >nul 2>nul && (set "EXTRA=%EXTRA% --include-package=yt_dlp_ejs --include-package-data=yt_dlp_ejs" & echo [OK] yt-dlp-ejs) || echo [CHUA CO] yt-dlp-ejs - YouTube co the khong tai duoc
python -c "import Cryptodome" >nul 2>nul && (set "EXTRA=%EXTRA% --include-package=Cryptodome" & echo [OK] pycryptodomex) || echo [CHUA CO] pycryptodomex - mot so video HLS ma hoa se khong tai duoc
rem edge-tts (tab Trinh doc van ban - giong Microsoft online): LUON len ban moi nhat truoc khi build (Microsoft doi co che ky thuong xuyen); bien dich cung vao exe.
python -m pip install -U "edge-tts>=7.0.0" || echo [Canh bao] Khong cap nhat duoc edge-tts - dung ban dang co.
python -c "import edge_tts" >nul 2>nul && (set "EXTRA=%EXTRA% --include-package=edge_tts --include-package=certifi --include-package-data=certifi" & echo [OK] edge-tts) || echo [CHUA CO] edge-tts - nguon giong Microsoft online se bao thieu thu vien
rem GPU cho phan 'hieu hinh anh' cua SmartCut (CLIP): thay onnxruntime ban CPU bang onnxruntime-directml - chay tren moi card DX12 (NVIDIA / AMD / Intel), khong can CUDA. Loi thi quay lai ban CPU, tool van chay.
python -m pip uninstall -y onnxruntime onnxruntime-directml onnxruntime-gpu >nul 2>nul
python -m pip install onnxruntime-directml && echo [OK] onnxruntime-directml: hieu hinh anh chay GPU || (python -m pip install onnxruntime & echo [Canh bao] Khong cai duoc onnxruntime-directml: phan hieu hinh anh se chay CPU.)
python preflight.py --fix-opencv --nuitka
if errorlevel 1 (echo. & echo [DUNG] Chua san sang build. Sua cac dong [LOI] o tren roi chay lai build_nuitka.bat. & pause & exit /b 1)
rem Tu kiem tra TU MA NGUON truoc khi bien dich (vai chuc giay): loi logic hien ra ngay, khong doi 30 phut - ca dem roi moi biet. Bo qua: set SKIP_PRESELFTEST=1
if "%SKIP_PRESELFTEST%"=="1" goto preselfdone
echo.
echo Dang tu kiem tra tu ma nguon truoc khi bien dich - mo cua so thu vai giay...
if exist selftest.txt del /q selftest.txt >nul 2>nul
python app.py --selftest
set RC0=%errorlevel%
del /q selftest.txt >nul 2>nul
if not "%RC0%"=="0" goto preselffail
echo [OK] Tu kiem tra tu ma nguon dat - bat dau bien dich.
goto preselfdone
:preselffail
echo.
echo [DUNG] Tu kiem tra tu ma nguon BAO LOI - dung truoc khi bien dich de khoi mat thoi gian. Xem cac dong LOI o tren.
echo        Neu ban chac day chi la loi cua rieng cach chay tu ma nguon, bo qua bang:  set SKIP_PRESELFTEST=1  roi chay lai build_nuitka.bat
pause
exit /b 1
:preselfdone
for /f "delims=" %%i in ('python -c "import os,pymediainfo;print(os.path.dirname(pymediainfo.__file__))"') do set PMI=%%i
if not exist "%PMI%\*.dll" (echo [CANH BAO] Khong thay MediaInfo.dll trong thu muc pymediainfo - chen audio vao project CapCut co the loi)
rem Don dep truoc khi build: dong tien trinh bien dich sot lai tu lan truoc (nguyen nhan loi WinError 32 - file bi giu), xoa build cu, thu lai vai lan neu Windows chua nha
taskkill /f /im ccache.exe >nul 2>nul
taskkill /f /im gcc.exe >nul 2>nul
taskkill /f /im cc1.exe >nul 2>nul
taskkill /f /im cc1plus.exe >nul 2>nul
taskkill /f /im collect2.exe >nul 2>nul
taskkill /f /im ld.exe >nul 2>nul
if exist nuitka-crash-report.xml del /q nuitka-crash-report.xml >nul 2>nul
set TRIES=0
:cleanbuild
if "%KEEP_BUILD%"=="1" goto keepbuild
if not exist nuitka_build goto cleandone
rmdir /s /q nuitka_build >nul 2>nul
if not exist nuitka_build goto cleandone
set /a TRIES+=1
if %TRIES% GEQ 6 goto cleanfail
echo Windows con giu thu muc nuitka_build, doi 3 giay roi xoa lai (lan %TRIES%/5)...
timeout /t 3 /nobreak >nul
goto cleanbuild
:cleanfail
echo.
echo [LOI] Khong xoa duoc thu muc nuitka_build: dang bi chuong trinh khac giu. Dong cac cua so Explorer / trinh soan thao dang mo thu muc nay,
echo       them thu muc nay vao ngoai le Windows Defender (hoac khoi dong lai may) roi chay lai build_nuitka.bat.
pause
exit /b 1
:keepbuild
echo [KEEP_BUILD=1] Giu nguyen thu muc nuitka_build, khong xoa. Neu Nuitka dung lai duoc cac tep da dich thi build se nhanh hon rat nhieu; loi la tu xoa thu muc nuitka_build roi chay lai khong dat KEEP_BUILD.
:cleandone
if exist dist\%APPSLUG% rmdir /s /q dist\%APPSLUG%
rem Tat ccache cua Nuitka: loi 'PermissionError WinError 32 ... ccache-NNNN.txt' = Windows / diet virus giu file log cua ccache luc Nuitka don dep sau khi dich xong.
rem Khong dung ccache thi khong co file do. Lan build dau khong cham hon (cache dang trong); chi cac lan build lai sau do cham hon.
set NOCACHE=
set PYTHONIOENCODING=utf-8
python -m nuitka --help 2>nul | findstr /c:"--disable-cache" >nul && set "NOCACHE=--disable-cache=ccache"
if not defined NOCACHE python -m nuitka --help 2>nul | findstr /c:"--disable-ccache" >nul && set "NOCACHE=--disable-ccache"
rem Tat LTO (toi uu luc lien ket): buoc lien ket cuoi cua ban lon rat lau va an RAM, tat di chi lam exe chay cham hon khong dang ke.
set LTO=
python -m nuitka --help 2>nul | findstr /c:"--lto" >nul && set "LTO=--lto=no"
set PYTHONIOENCODING=
if defined NOCACHE (echo [OK] Tat ccache cua Nuitka: %NOCACHE%) else (echo [CANH BAO] Khong thay co tat ccache trong ban Nuitka nay - van build, neu gap WinError 32 thi cap nhat Nuitka: pip install -U nuitka)
rem So tien trinh bien dich C theo RAM con trong (moi gcc -O3 cua module lon an ~3 GB): chay bang so nhan CPU tren may it RAM -> het RAM, may dung o cung, gcc bi giet -> loi 'Failed unexpectedly in Scons C backend compilation'.
rem Muon tu chon: set JOBS=4 roi chay build_nuitka.bat (JOBS=1 cham nhung it ton RAM nhat).
if not defined JOBS for /f "delims=" %%i in ('python buildjobs.py') do set JOBS=%%i
if not defined JOBS set JOBS=2
python buildjobs.py --info
set ATTEMPT=1
:nuitkarun
python -m nuitka --standalone --assume-yes-for-downloads --jobs=%JOBS% ^
  --output-dir=nuitka_build --remove-output --output-filename=%APPSLUG%.exe ^
  --windows-console-mode=disable --windows-icon-from-ico=autostudio.ico ^
  --enable-plugin=tk-inter ^
  --include-package=capcut_tts_api --include-package=pycapcut --include-package-data=pycapcut --include-package=pymediainfo ^
  --include-package=subvoice --include-package=smartcut --include-package=ninhdon --include-package=datahub --include-package=selfupdate --include-package=ytdl --include-data-files=ytdl/douyin_direct/vendor/APACHE-2.0.txt=ytdl/douyin_direct/vendor/APACHE-2.0.txt --include-data-files=ytdl/douyin_direct/vendor/NOTICE.txt=ytdl/douyin_direct/vendor/NOTICE.txt --include-data-dir=ninhdon/ref=ninhdon/ref --include-data-dir=edit_assets=edit_assets ^
  %EXTRA% %NOCACHE% %LTO% ^
  --include-package=playwright --include-package-data=playwright --nofollow-import-to=playwright.async_api ^
  --include-package=rapidocr_onnxruntime --include-package-data=rapidocr_onnxruntime ^
  --include-package=onnxruntime --include-package-data=onnxruntime ^
  --include-package=cv2 --include-package=yaml --include-package=shapely --include-package=pyclipper ^
  --python-flag=no_docstrings --python-flag=no_asserts ^
  "--company-name=%APPNAME%" "--product-name=%APPNAME%" "--file-description=%APPNAME%" --file-version=%APPVER%.0 --product-version=%APPVER%.0 ^
  app.py
if not errorlevel 1 goto nuitkaok
taskkill /f /im ccache.exe >nul 2>nul
taskkill /f /im gcc.exe >nul 2>nul
taskkill /f /im cc1.exe >nul 2>nul
taskkill /f /im cc1plus.exe >nul 2>nul
taskkill /f /im collect2.exe >nul 2>nul
taskkill /f /im ld.exe >nul 2>nul
if %ATTEMPT% GEQ 2 goto nuitkafail
set /a ATTEMPT+=1
set JOBS=2
echo.
echo [THU LAI] Nuitka bao loi. Thu lai 1 lan voi --jobs=2 (it ton RAM hon), giu nguyen cac tep da dich nen nhanh hon lan dau...
goto nuitkarun
:nuitkafail
echo.
echo LOI BUILD. Xem thong bao phia tren va gui anh / noi dung cua so nay cho minh.
echo Neu la WinError 32 ^(file bi giu^): dong cua so Explorer dang mo thu muc nay, them thu muc nay va %%LOCALAPPDATA%%\Nuitka vao ngoai le Windows Defender, hoac dat thu muc o duong dan ngan, vd E:\AutoStudio, roi chay lai.
python buildfail.py .
pause
exit /b 1
:nuitkaok
if not exist nuitka_build\app.dist\%APPSLUG%.exe (echo Khong thay ket qua build & pause & exit /b 1)
if not exist dist mkdir dist
move nuitka_build\app.dist dist\%APPSLUG% >nul
rem Nuitka moi tu tim va dua MediaInfo.dll vao ban build (khong tu chen nua, tranh loi "data file conflicts with dll"). Neu chua co thi chep tay.
if not exist "dist\%APPSLUG%\pymediainfo\MediaInfo.dll" (
  if not exist "dist\%APPSLUG%\pymediainfo" mkdir "dist\%APPSLUG%\pymediainfo"
  copy /y "%PMI%\*.dll" "dist\%APPSLUG%\pymediainfo\" >nul
)
rmdir /s /q nuitka_build
rem Thu vien GPU NVIDIA (~1 GB) KHONG dua vao ban phat hanh (nang, zip rat to): nguoi dung tai trong tab "Tai du lieu can thiet". Muon kem san thi: set WITH_CUDA=1 roi chay build_nuitka.bat
if "%WITH_CUDA%"=="1" python copy_cuda.py "dist\%APPSLUG%"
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
  echo [DUNG] Tu kiem tra BAO LOI - KHONG phat hanh ban nay. Xem selftest.txt o tren / trong dist\%APPSLUG%.
  pause
  exit /b 1
)
del /q "dist\%APPSLUG%\selftest.txt" >nul 2>nul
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
echo XONG! Tu kiem tra OK.
echo   Chay thu : dist\%APPSLUG%\%APPSLUG%.exe
if defined HAVESETUP echo   NGUOI MOI cai lan dau: gui tep  %SETUP%  - mo ra, bam Cai dat, tu tai du lieu, xong la dung. CHI gui tep nay, KHONG gui ma nguon.
if exist "%ZIPF%" echo   CAP NHAT cho nguoi dang dung: dat CA HAI tep  %ZIPF%  va  dist\update.json  len cung 1 cho tren mang, vi du 2 tep dinh kem cua 1 Release GitHub.
echo     Ghi dia chi https://... cua update.json vao UPDATE_URL trong appinfo.py, 1 lan, TRUOC khi build ban dau tien - xem README.
pause
