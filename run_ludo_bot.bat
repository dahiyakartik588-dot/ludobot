@echo off
title Ludo Telegram Bot
cd /d "%~dp0"

:loop
echo [%date% %time%] Starting Ludo bot...
python bot.py

echo [%date% %time%] Bot stopped or crashed. Restarting in 5 seconds...
timeout /t 5 /nobreak >nul
goto loop
