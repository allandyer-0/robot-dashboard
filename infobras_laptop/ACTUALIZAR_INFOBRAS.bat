@echo off
chcp 65001 >nul
title Actualizar InfObras - Dashboard Presidencial
cd /d "%~dp0"
where python >nul 2>nul || (echo Falta Python. Instalelo desde https://www.python.org/downloads/ marcando "Add python.exe to PATH". & pause & exit /b)
echo Preparando (solo tarda la primera vez)...
python -m pip install --quiet --disable-pip-version-check pandas openpyxl "psycopg[binary]" >nul 2>nul
python actualizar_infobras.py
