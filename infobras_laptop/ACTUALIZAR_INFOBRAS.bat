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
if not defined PY (
  echo [X] No encuentro Python en esta computadora.
  echo     Instalelo desde https://www.python.org/downloads/ y marque "Add python.exe to PATH".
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
