@echo off
setlocal DisableDelayedExpansion
set "profile="
if /i "%~1"=="--key" (
  set "profile=--key"
  shift /1
)
if not "%~3"=="" goto usage
if "%~1"=="" (
  goto usage
)
set "source=%~f1"
set "master=%~f2"
if /i "%~x1"==".png" (
  if "%~2"=="" goto usage
  set "source=%~f2"
  set "master=%~f1"
)
pushd "%~dp0..\.."
if defined master (
  ".runtime\python\python.exe" -B "script\livp\livp.py" make "%source%" %profile% --master "%master%"
) else (
  ".runtime\python\python.exe" -B "script\livp\livp.py" make "%source%" %profile%
)
set "result=%errorlevel%"
popd
pause
exit /b %result%
:usage
echo Drop one MP4 or MOV file and optionally one 2140 x 4630 PNG.
echo Or pair an existing compact LIVP with its matching PNG.
pause
exit /b 1
