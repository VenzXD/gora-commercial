@echo off
cd /d D:\agro-work\commercial\09_WORK
set PY=D:\agro-work\venv\Scripts\python.exe
set PYTHONIOENCODING=utf-8
if not exist analysis.json %PY% analyze.py || exit /b 1
if exist ..\04_AUDIO\vo_source\GORA_VO_v1.wav if not exist vo_words.json %PY% makevo.py || exit /b 1
%PY% music.py || exit /b 1
%PY% grade.py H || exit /b 1
%PY% grade.py V || exit /b 1
%PY% gfx.py H || exit /b 1
%PY% render.py H all || exit /b 1
%PY% gfx.py V || exit /b 1
%PY% render.py V all || exit /b 1
echo ALLDONE
