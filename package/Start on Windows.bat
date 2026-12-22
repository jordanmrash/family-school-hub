@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0app\install.ps1"
if not defined FAMILY_HUB_QUIET pause
