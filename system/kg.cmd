@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0kg.ps1" %*
exit /b %ERRORLEVEL%
