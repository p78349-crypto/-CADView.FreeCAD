@echo off
setlocal
chcp 65001 > nul

:: Launches the bundled portable FreeCAD, adding the freecad-ai
:: addon via --module-path (no --user-path option exists in
:: FreeCAD; -M/--module-path is the documented way to load an
:: extra workbench without installing into %APPDATA%\FreeCAD).
set "FREECAD_EXE=%~dp0..\FreeCAD_1.1.3-Windows-x86_64-py311\bin\FreeCAD.exe"
set "ADDON_MOD=%~dp0..\freecad_user\Mod\freecad-ai"

if not exist "%FREECAD_EXE%" (
    echo [ERROR] Portable FreeCAD not found: %FREECAD_EXE%
    pause & exit /b 1
)

if not exist "%ADDON_MOD%" (
    echo [ERROR] freecad-ai addon not found: %ADDON_MOD%
    pause & exit /b 1
)

start "" "%FREECAD_EXE%" --module-path="%ADDON_MOD%"
exit /b 0
