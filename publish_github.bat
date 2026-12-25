@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo PromptCoach GitHub'a yukleniyor...
where gh >nul 2>&1 || (echo GitHub CLI bulunamadi. & pause & exit /b 1)
gh auth status >nul 2>&1
if errorlevel 1 (
  echo Tarayicida GitHub girisi acilacak. Ekrandaki kodu kopyalayip onayla.
  gh auth login --hostname github.com --web --git-protocol https
)
for /f "delims=" %%i in ('gh api user --jq .login') do set GHUSER=%%i
echo GitHub kullanicisi: %GHUSER%
if not exist .git (
  git init
  git checkout -b main
)
git config user.name >nul 2>&1 || git config user.name "Mirza Kaan Sen"
git config user.email >nul 2>&1 || git config user.email "%GHUSER%@users.noreply.github.com"
git add -A
git commit -m "PromptCoach: agentic prompt analysis, refinement and evaluation (SE421 final project)"
gh repo view %GHUSER%/promptcoach >nul 2>&1
if errorlevel 1 (
  gh repo create promptcoach --public --source=. --remote=origin --push --description "Agentic AI assistant that analyzes, refines and evaluates prompts with the Five-Step Framework (SE421 Prompt Engineering final project)"
) else (
  git remote get-url origin >nul 2>&1 || git remote add origin https://github.com/%GHUSER%/promptcoach.git
  git push -u origin main
)
gh repo view %GHUSER%/promptcoach --json url --jq .url > github_url.txt
echo.
type github_url.txt
echo BITTI!
pause
