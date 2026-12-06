@echo off
chcp 65001 >nul
title Actualizar InfObras - Dashboard Presidencial
cd /d "%~dp0"
echo ============================================
echo   Actualizar InfObras - Dashboard Presidencial
echo ============================================
echo.
if not exist "actualizar_infobras.py" (
  echo [X] No encuentro actualizar_infobras.py en esta carpeta.
  echo     Primero DESCOMPRIMA el zip: clic derecho ^> "Extraer todo", y corra el .bat desde la carpeta extraida.
  goto fin
)
set PY=
py -3 -c "import sys" >nul 2>nul && set PY=py -3
if not defined PY python -c "import sys" >nul 2>nul && set PY=python
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY (
  echo No hay Python en esta computadora: lo instalo ahora ^(solo la primera vez, 1-2 minutos^)...
  winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)
if not defined PY (
  echo [X] No se pudo instalar Python automaticamente.
  echo     Instalelo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH" y vuelva a hacer doble clic.
  goto fin
)
echo Usando: %PY%
echo Preparando librerias (solo tarda la primera vez)...
%PY% -m pip install --quiet --disable-pip-version-check pandas openpyxl "psycopg[binary]"
if errorlevel 1 (
  echo [X] No se pudieron instalar las librerias. Mande una captura de esta ventana.
  goto fin
)
echo.
%PY% actualizar_infobras.py
:fin
echo.
pause
