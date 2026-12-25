@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
if not exist .env (
  echo Gemini API anahtarini yapistir ^(sag tik = yapistir^) ve Enter'a bas:
  set /p KEY=
)
if not exist .env (
  call echo GEMINI_API_KEY=%%KEY%%> .env
)
echo.
echo PromptCoach deneyi calisiyor. Bu pencereyi KAPATMA (yaklasik 30 dakika surer)...
echo === PromptCoach experiment runner === > run_log.txt
python --version >> run_log.txt 2>&1
echo [1/4] Paketler kuruluyor...
python -m pip install -q -r requirements.txt >> run_log.txt 2>&1
echo [2/4] Deney 1: 30 prompt...
echo --- experiment 1: main loop --- >> run_log.txt
python -u experiments\run_experiment.py >> run_log.txt 2>&1
echo [3/4] Deney 2: teknik karsilastirma...
echo --- experiment 2: techniques --- >> run_log.txt
python -u experiments\run_techniques.py >> run_log.txt 2>&1
echo [4/4] Analiz...
echo --- analysis --- >> run_log.txt
python -u experiments\analyze_results.py >> run_log.txt 2>&1
echo === ALL DONE === >> run_log.txt
echo.
echo BITTI! Pencereyi kapatabilirsin.
pause
