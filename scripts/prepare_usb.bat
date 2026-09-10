@echo off
setlocal
chcp 65001 > nul

:: Copies a Vulkan build of llama-server.exe (works on AMD, NVIDIA,
:: and Intel GPUs - no vendor-specific build needed) + a small GGUF
:: model into CADView\llm, so the whole CADView folder becomes
:: portable (no local LLM setup needed on the target PC).
:: Portable FreeCAD is not handled here - place it directly at the
:: project root (a folder named FreeCAD_<version>-Windows-x86_64...).
::
:: Set SRC_BIN / SRC_MODEL below to wherever YOU downloaded them
:: (e.g. a llama.cpp Vulkan release + any small instruct GGUF model).
set "SRC_BIN=%~1"
set "SRC_MODEL=%~2"
set "DST=%~dp0..\llm"

if "%SRC_BIN%"=="" (
    echo Usage: prepare_usb.bat ^<llama-server build folder^> ^<model .gguf path^>
    echo Example:
    echo   prepare_usb.bat "D:\llama-vulkan-build" "D:\models\small-model.gguf"
    pause & exit /b 1
)

if not exist "%SRC_BIN%" (
    echo [ERROR] source llama-server build not found: %SRC_BIN%
    pause & exit /b 1
)
if not exist "%SRC_MODEL%" (
    echo [ERROR] source model not found: %SRC_MODEL%
    pause & exit /b 1
)

mkdir "%DST%\model" 2>nul

echo Copying llama-server binaries (Vulkan, AMD/NVIDIA/Intel)...
copy /Y "%SRC_BIN%\llama-server.exe" "%DST%\" >nul
copy /Y "%SRC_BIN%\*.dll" "%DST%\" >nul

echo Copying model...
copy /Y "%SRC_MODEL%" "%DST%\model\" >nul

echo Done. CADView\llm is now portable.
exit /b 0
