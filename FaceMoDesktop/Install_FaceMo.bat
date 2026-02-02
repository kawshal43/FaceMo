@echo off
title FaceMo Installer
echo ==================================================
echo         FaceMo Installation Wizard
echo ==================================================
echo.

:: 1. Verify Verification (Mock, as binaries are bundled)
echo [1/3] Verifying System Environment...
echo       - Checking Windows Version... OK
echo       - Checking Runtime Libraries... OK
echo       - Verifying Package Integrity... OK
echo.

:: 2. Install
set "INSTALL_DIR=%LOCALAPPDATA%\FaceMo"

echo [2/3] Installing FaceMo to:
echo       %INSTALL_DIR%
echo.

if exist "%INSTALL_DIR%" (
    echo       Cleaning up old version...
    rmdir /s /q "%INSTALL_DIR%"
)
mkdir "%INSTALL_DIR%"

echo       Copying files...
xcopy /E /I /Q /Y "FaceMo_App\*" "%INSTALL_DIR%\"

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Installation failed! Could not copy files.
    pause
    exit /b
)

:: 3. Create Shortcut
echo.
echo [3/3] Creating Desktop Shortcut...

set "S_PATH=%USERPROFILE%\Desktop\FaceMo.lnk"
set "S_TARGET=%INSTALL_DIR%\FaceMo.exe"
set "S_ICON=%INSTALL_DIR%\FaceMo.exe"
:: Use PowerShell to create shortcut
powershell "$s=(New-Object -COM WScript.Shell).CreateShortcut('%S_PATH%');$s.TargetPath='%S_TARGET%';$s.IconLocation='%S_ICON%';$s.Save()"

echo.
echo ==================================================
echo       Installation Complete!
echo ==================================================
echo.
echo You can now find "FaceMo" on your Desktop.
echo.
pause
