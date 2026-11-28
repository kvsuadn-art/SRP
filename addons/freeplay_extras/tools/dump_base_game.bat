@echo off
rem Run in the gamedata folder: copy this .bat and dump_base_game.ps1 there and double click.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0dump_base_game.ps1"
pause
