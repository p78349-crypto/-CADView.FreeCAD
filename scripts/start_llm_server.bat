@echo off
setlocal
chcp 65001 > nul

:: Starts the CADView-dedicated local LLM server (FunctionGemma-270M).
:: Uses a separate port (8090) from the main model_registry (8038)
:: since CADView is meant to run standalone on any PC.
set "SERVER=%~dp0..\llm\llama-server.exe"
set "MODEL=%~dp0..\llm\model\functiongemma-270m-it-Q4_K_M.gguf"
set "PORT=8090"

if not exist "%SERVER%" (
    echo [ERROR] llama-server.exe not found: %SERVER%
    echo Run scripts\prepare_usb.bat first on the dev machine.
    pause & exit /b 1
)

if not exist "%MODEL%" (
    echo [ERROR] model not found: %MODEL%
    pause & exit /b 1
)

for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%PORT% " ^| findstr "LISTENING"') do taskkill /PID %%p /F >nul 2>&1
timeout /t 2 /nobreak > nul

echo [CADView LLM] FunctionGemma-270M :%PORT%
start "CADView LLM :%PORT%" "%SERVER%" --model "%MODEL%" --host 127.0.0.1 --port %PORT% --ctx-size 4096 -ngl 99 --threads 4 --parallel 1 --jinja
exit /b 0
