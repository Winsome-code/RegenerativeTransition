@echo off
cd /d "%~dp0scripts"
python -m pip install -q -r requirements.txt
python photo_processor.py
pause
