@echo off
cd /d "%~dp0"
python play_pc.py
if errorlevel 1 pause
