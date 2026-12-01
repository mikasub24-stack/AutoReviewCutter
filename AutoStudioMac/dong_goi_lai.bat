@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul || (echo Chua cai Python. & pause & exit /b 1)
set APPSLUG=
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.SLUG)"') do set APPSLUG=%%i
if "%APPSLUG%"=="" (echo Khong doc duoc appinfo.py - giai nen DU ca thu muc roi chay lai. & pause & exit /b 1)
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.NAME)"') do set APPNAME=%%i
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.VERSION)"') do set APPVER=%%i
title Dong goi lai %APPNAME% %APPVER%
echo ============================================================
echo  %APPNAME% %APPVER%  -  DONG GOI LAI tu ban da build
echo  KHONG bien dich lai: chi nen zip cap nhat + tao Setup.exe + update.json
echo  tu thu muc dist\%APPSLUG% dang co. Mat vai phut thay vi vai gio.
echo ============================================================
if not exist "dist\%APPSLUG%\%APPSLUG%.exe" (echo Chua co dist\%APPSLUG%\%APPSLUG%.exe - hay chay build.bat truoc. & pause & exit /b 1)
if exist "dist\%APPSLUG%\selftest.txt" (
  echo.
  echo --- Ket qua tu kiem tra cua lan build truoc ---
  type "dist\%APPSLUG%\selftest.txt"
  echo -----------------------------------------------
) else (
  echo [Luu y] Khong thay selftest.txt - khong biet lan build truoc da qua tu kiem tra chua.
)
echo.
echo CHI dong goi khi cac dong LOI o tren dung la loi cua chinh buoc kiem tra, khong phai loi cua app.
echo Neu con nghi ngo: dong cua so nay va chay build.bat de build lai day du.
choice /m "Van dong goi ban nay"
if errorlevel 2 exit /b 1
del /q "dist\%APPSLUG%\selftest.txt" >nul 2>nul
set ZIPF=dist\%APPSLUG%_v%APPVER%.zip
if exist "%ZIPF%" del /q "%ZIPF%"
echo.
echo Dang nen zip cap nhat - vai chuc giay den vai phut...
python make_zip.py "dist\%APPSLUG%" "%ZIPF%"
if errorlevel 1 (echo [LOI] Khong tao duoc zip cap nhat. & pause & exit /b 1)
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
:packed
python make_update.py "%ZIPF%"
echo.
echo XONG! Da dong goi lai tu ban build co san.
if defined HAVESETUP echo   NGUOI MOI cai lan dau: gui tep  %SETUP%
echo   CAP NHAT cho nguoi dang dung: dat CA HAI tep  %ZIPF%  va  dist\update.json  len cung 1 cho tren mang.
pause
