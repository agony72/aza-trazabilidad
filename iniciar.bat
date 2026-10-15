@echo off
rem Doble clic para iniciar el prototipo (ver iniciar.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar.ps1" %*
if errorlevel 1 pause
