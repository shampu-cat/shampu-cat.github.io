@echo off
rem Builds one portable Shampu.exe from this folder. Needs Python 3 (python.org) on this PC, once.
cd /d "%~dp0"
where python >nul 2>nul || (echo Python 3 is not installed. Get it from python.org, tick "Add python.exe to PATH", then run this again. & pause & exit /b 1)
echo Installing the builder (PyInstaller)...
python -m pip install --upgrade pyinstaller || goto failed
echo Building Shampu.exe...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name Shampu --add-data "frames;frames" cat_pet.py || goto failed
copy /y "dist\Shampu.exe" "Shampu.exe" >nul || goto failed
rmdir /s /q build dist 2>nul
del Shampu.spec 2>nul
echo.
echo Done: Shampu.exe is ready. Copy it anywhere (the frames are inside it) and double-click it.
pause
exit /b 0
:failed
echo.
echo Build failed - see the messages above.
pause
exit /b 1
