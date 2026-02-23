@echo off
title Dashboard Agrícola — Turso Edition
echo ============================================================
echo   Dashboard Agrícola — Turso Edition
echo ============================================================
echo.

REM Verificar Python
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python no encontrado. Instálalo: https://python.org
    pause
    exit /b 1
)

REM Verificar Node
where node >nul 2>nul  
if %errorlevel% neq 0 (
    echo [ERROR] Node.js no encontrado. Instálalo: https://nodejs.org
    pause
    exit /b 1
)

echo [1/4] Instalando dependencias Python...
cd backend
pip install -r requirements.txt --quiet

echo [2/4] Instalando dependencias Frontend...
cd ..\frontend
call npm install --silent

echo [3/4] Iniciando Backend (puerto 8080)...
cd ..\backend
start "Backend" cmd /c "python main.py"

echo [4/4] Iniciando Frontend (puerto 5173)...
cd ..\frontend
timeout /t 3 /nobreak >nul
start "Frontend" cmd /c "npm run dev"

echo.
echo ============================================================
echo   Backend:  http://localhost:8080
echo   Frontend: http://localhost:5173
echo ============================================================
echo.
echo Presiona cualquier tecla para cerrar ambos servidores...
pause >nul
taskkill /FI "WINDOWTITLE eq Backend" /F >nul 2>nul
taskkill /FI "WINDOWTITLE eq Frontend" /F >nul 2>nul
