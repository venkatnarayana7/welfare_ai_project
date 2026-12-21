@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Welfare AI Framework - Setup and Launch
cd /d "%~dp0"

echo ================================================================
echo   Welfare AI Framework - one-click setup and launch
echo ================================================================
echo.

rem ---- Safety check: must be run from the extracted folder ----------------
if not exist "package.json" (
    echo [ERROR] package.json was not found next to this file.
    echo         Please EXTRACT the whole zip first, then double-click this file
    echo         from inside the extracted folder.
    echo.
    pause
    exit /b 1
)

set "NEXT_TELEMETRY_DISABLED=1"

rem ---- 1/4  Node.js --------------------------------------------------------
call :check_node
if errorlevel 1 (
    echo [1/4] Node.js 20.9 or newer is needed. Installing it now...
    call :install_node
    call :check_node
    if errorlevel 1 (
        echo.
        echo [ERROR] Node.js could not be installed automatically.
        echo         Install the LTS version from https://nodejs.org and run this file again.
        echo.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Node.js is already installed.
)
for /f "delims=" %%V in ('node -v') do echo        Version %%V

rem ---- 2/4  Website dependencies (Next.js, React, Tailwind CSS, ...) --------
echo.
if not exist "node_modules\next\package.json" (
    echo [2/4] Downloading website dependencies. This needs internet and can take a few minutes the first time...
    call npm install --no-audit --no-fund
    if errorlevel 1 (
        echo.
        echo [ERROR] npm install failed. Check your internet connection and run this file again.
        echo.
        pause
        exit /b 1
    )
) else (
    echo [2/4] Dependencies are already installed.
)

rem ---- Backend runtime. A copied venv may point to another computer. ----
set "PORTAL_PYTHON=%CD%\backend\.venv\Scripts\python.exe"
"%PORTAL_PYTHON%" -c "import fastapi, uvicorn, psycopg, sqlalchemy, pgvector, pymupdf, yaml, httpx" >nul 2>&1
if not errorlevel 1 goto :backend_ready
set "PORTAL_PYTHON=%CD%\backend\.capstone-env\Scripts\python.exe"
"%PORTAL_PYTHON%" -c "import fastapi, uvicorn, psycopg, sqlalchemy, pgvector, pymupdf, yaml, httpx" >nul 2>&1
if not errorlevel 1 goto :backend_ready
echo Preparing the local Python environment...
py -3 -m venv backend\.capstone-env
if errorlevel 1 goto :failed
"%PORTAL_PYTHON%" -m pip install -r backend\requirements.txt
if errorlevel 1 goto :failed
:backend_ready
if not exist "backend\pg-local\node_modules\@electric-sql\pglite\package.json" (
    call npm ci --prefix backend/pg-local --ignore-scripts --no-audit --no-fund
    if errorlevel 1 goto :failed
)
set "MODE=--groq"
if /i "%~1"=="--search" set "MODE=--search"
if /i "%~1"=="--demo" set "MODE=--demo"
if /i "%~1"=="--smoke" set "MODE=--groq --smoke"
if not exist "storage\e5\model.safetensors" (
    if /i "%~1"=="--smoke" goto :failed
    echo Local model missing. Starting the rules demo.
    set "MODE=--demo"
)
set "PYTHONUTF8=1"
set "BACKEND_URL=http://127.0.0.1:8000"

rem ---- 3/4  Build ----------------------------------------------------------
echo.
if not exist ".next\BUILD_ID" (
    echo [3/4] Building the website...
    call npm run build
    if errorlevel 1 (
        echo.
        echo [ERROR] The build failed. Please send a screenshot of this window to the developer.
        echo.
        pause
        exit /b 1
    )
) else (
    echo [3/4] Website is already built.
)

rem ---- 4/4  Start the server on a free port and open the browser -----------
echo.
set "PORT_TRY=3000"
:find_port
netstat -ano | findstr /R /C:":!PORT_TRY! .*LISTENING" >nul 2>&1
if not errorlevel 1 (
    set /a PORT_TRY+=1
    if !PORT_TRY! GTR 3020 (
        echo [ERROR] No free port between 3000 and 3020. Close other programs and try again.
        pause
        exit /b 1
    )
    goto :find_port
)
set "PORT=!PORT_TRY!"

echo [4/4] Starting Welfare AI on this PC. Keep this window open.
node start-portal.mjs %MODE%
if errorlevel 1 goto :failed
exit /b 0

:failed
echo [ERROR] Welfare AI could not start. See the message above.
if /i not "%~1"=="--smoke" pause
exit /b 1

rem =========================== subroutines ===============================

:check_node
where node >nul 2>&1
if errorlevel 1 exit /b 1
node -e "var v=process.versions.node.split('.').map(Number);process.exit((v[0]>20||(v[0]===20&&v[1]>=9))?0:1)" >nul 2>&1
exit /b %errorlevel%

:install_node
where winget >nul 2>&1
if not errorlevel 1 (
    echo        Installing with winget. A permission prompt may appear...
    winget install -e --id OpenJS.NodeJS.LTS --silent --accept-package-agreements --accept-source-agreements
)
set "PATH=%ProgramFiles%\nodejs;%LOCALAPPDATA%\Programs\nodejs;%PATH%"
call :check_node
if not errorlevel 1 exit /b 0

echo        Downloading the Node.js installer from nodejs.org ...
set "NODE_MSI=%TEMP%\node-lts-x64.msi"
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri 'https://nodejs.org/dist/v22.12.0/node-v22.12.0-x64.msi' -OutFile \"%NODE_MSI%\""
if errorlevel 1 exit /b 1
echo        Running the installer. Please accept the permission prompt...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process msiexec.exe -ArgumentList '/i',\"\"\"%NODE_MSI%\"\"\",'/passive','/norestart' -Verb RunAs -Wait"
set "PATH=%ProgramFiles%\nodejs;%PATH%"
exit /b 0
