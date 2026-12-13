@echo off
setlocal
set RUN_CACHE_DISABLED=true
pushd "%~dp0dbt" || exit /b 1
"%~dp0.venv\Scripts\dotenv.exe" -f "%~dp0.env" run -- "%~dp0.venv\Scripts\dbt.exe" %*
set "result=%errorlevel%"
popd
exit /b %result%
