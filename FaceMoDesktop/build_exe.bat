@echo off
echo ==================================================
echo      FaceMo Desktop - Windows Build Script
echo ==================================================
echo.

echo [1/3] Installing Dependencies...
pip install -r requirements.txt
pip install pyinstaller

echo.
echo [2/3] Building Executable with PyInstaller...
echo       This may take a minute.
pyinstaller --clean facemo.spec

echo.
echo [3/3] Building Installer Package...
mkdir "dist\FaceMo_Installer" 2>nul
mkdir "dist\FaceMo_Installer\FaceMo_App" 2>nul

echo       Copying App Files...
xcopy /E /I /Q /Y "dist\FaceMo\*" "dist\FaceMo_Installer\FaceMo_App\"

echo       Copying Installer Script...
copy "Install_FaceMo.bat" "dist\FaceMo_Installer\"

echo.
echo ==================================================
echo [4/4] Build Complete!
echo.
echo The Installable Package is ready at:
echo    dist\FaceMo_Installer
echo.
echo 1. Open "dist\FaceMo_Installer"
echo 2. Zip this folder.
echo 3. Send it to users.
echo 4. They run "Install_FaceMo.bat" to install.
echo ==================================================
pause
