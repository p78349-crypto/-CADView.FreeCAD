@echo off
setlocal
chcp 65001 > nul

:: DEV-MACHINE ONLY. Copies llama-server.exe (Vulkan build - works
:: on AMD, NVIDIA, and Intel GPUs, no vendor-specific build needed)
:: + dlls + the model into CADView\llm, so the whole CADView folder
:: becomes portable (no local LLM setup needed on the target PC).
:: Portable FreeCAD is not handled here - it already sits directly
:: at the CADView project root (FreeCAD_1.1.3-Windows-x86_64-py311\).
set "SRC_BIN=C:\Users\plain\project\AI-Model-Local\llama-b10472-bin-win-vulkan-x64"
set "SRC_MODEL=C:\Users\plain\project\AI-Model-Local\functiongemma-270m-it-GGUF\functiongemma-270m-it-Q4_K_M.gguf"
set "DST=%~dp0..\llm"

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
