@echo off
set "CFLITE_SUPERVISED=1"
cd /d "%~dp0"
:loop
python main.py
if errorlevel 42 if not errorlevel 43 goto loop
if errorlevel 1 pause
