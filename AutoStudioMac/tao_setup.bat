@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem TAO LAI CHI Setup.exe tu ban da build (dist\<AppSlug>) - KHONG build lai chuong trinh (mat vai chuc giay den vai phut).
rem Can: da chay build.bat xong (co dist\<AppSlug>\<AppSlug>.exe) va da cai Inno Setup 6 (mien phi: https://jrsoftware.org/isdl.php).
where python >nul 2>nul || (echo Chua cai Python. & pause & exit /b 1)
set APPSLUG=
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.SLUG)"') do set APPSLUG=%%i
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.NAME)"') do set APPNAME=%%i
for /f "delims=" %%i in ('python -c "import appinfo;print(appinfo.VERSION)"') do set APPVER=%%i
if "%APPSLUG%"=="" (echo Khong doc duoc appinfo.py - hay chay file nay trong thu muc chuong trinh. & pause & exit /b 1)
if not exist "dist\%APPSLUG%\%APPSLUG%.exe" (echo Chua co dist\%APPSLUG%\%APPSLUG%.exe - hay chay build.bat truoc. & pause & exit /b 1)
set ISCC=
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 7\ISCC.exe" "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe") do if exist %%P set "ISCC=%%~P"
if not defined ISCC (echo Chua thay Inno Setup. Cai ban 6 tai https://jrsoftware.org/isdl.php roi chay lai file nay. & pause & exit /b 1)
echo Dung: %ISCC%
set SETUP=dist\%APPSLUG%_Setup_%APPVER%.exe
if exist "%SETUP%" del /q "%SETUP%"
echo.
echo Dang tao trinh cai dat - vai chuc giay den vai phut...
"%ISCC%" /Qp "/DAppVer=%APPVER%" "/DAppName=%APPNAME%" "/DAppSlug=%APPSLUG%" installer.iss
if errorlevel 1 (echo. & echo [LOI] Inno Setup bao loi o tren - chup man hinh nay gui lai. & pause & exit /b 1)
if not exist "%SETUP%" (echo [LOI] Khong thay tep %SETUP% & pause & exit /b 1)
echo.
echo XONG! Da tao: %SETUP%
pause
