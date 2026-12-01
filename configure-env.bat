@echo off
title STH-WEB Environment Configuration Wizard
cls
echo =======================================================
echo          STH-WEB Environment Configuration Wizard
echo =======================================================
echo.
echo Configure backend database and port settings for STH-WEB.
echo Press ENTER to accept default values shown in brackets [].
echo.

set DB_HOST_DEFAULT=localhost
set /p DB_HOST="Database Host [%DB_HOST_DEFAULT%]: "
if "%DB_HOST%"=="" set DB_HOST=%DB_HOST_DEFAULT%

set DB_PORT_DEFAULT=5432
set /p DB_PORT="Database Port [%DB_PORT_DEFAULT%]: "
if "%DB_PORT%"=="" set DB_PORT=%DB_PORT_DEFAULT%

set DB_NAME_DEFAULT=gauge_calibration
set /p DB_NAME="Database Name [%DB_NAME_DEFAULT%]: "
if "%DB_NAME%"=="" set DB_NAME=%DB_NAME_DEFAULT%

set DB_USER_DEFAULT=postgres
set /p DB_USER="Database Username [%DB_USER_DEFAULT%]: "
if "%DB_USER%"=="" set DB_USER=%DB_USER_DEFAULT%

set DB_PASSWORD_DEFAULT=root123
set /p DB_PASSWORD="Database Password [%DB_PASSWORD_DEFAULT%]: "
if "%DB_PASSWORD%"=="" set DB_PASSWORD=%DB_PASSWORD_DEFAULT%

set BACKEND_PORT_DEFAULT=5655
set /p BACKEND_PORT="Backend Server Port [%BACKEND_PORT_DEFAULT%]: "
if "%BACKEND_PORT%"=="" set BACKEND_PORT=%BACKEND_PORT_DEFAULT%

set WS_PORT_DEFAULT=5676
set /p WS_PORT="WebSocket Port [%WS_PORT_DEFAULT%]: "
if "%WS_PORT%"=="" set WS_PORT=%WS_PORT_DEFAULT%

set DB_FLUSH_THRESHOLD_DEFAULT=500
set /p DB_FLUSH_THRESHOLD="DB Flush Threshold [%DB_FLUSH_THRESHOLD_DEFAULT%]: "
if "%DB_FLUSH_THRESHOLD%"=="" set DB_FLUSH_THRESHOLD=%DB_FLUSH_THRESHOLD_DEFAULT%

echo.
echo Writing configuration to .env...

(
  echo # ==========================================
  echo # Backend Configuration (.env)
  echo # ==========================================
  echo.
  echo DB_HOST=%DB_HOST%
  echo DB_PORT=%DB_PORT%
  echo DB_NAME=%DB_NAME%
  echo DB_USER=%DB_USER%
  echo DB_PASSWORD=%DB_PASSWORD%
  echo DATABASE_URL=postgresql+psycopg2://%DB_USER%:%DB_PASSWORD%@%DB_HOST%:%DB_PORT%/%DB_NAME%
  echo.
  echo DB_FLUSH_THRESHOLD=%DB_FLUSH_THRESHOLD%
  echo.
  echo HOST=0.0.0.0
  echo PORT=%BACKEND_PORT%
  echo BACKEND_PORT=%BACKEND_PORT%
  echo WS_PORT=%WS_PORT%
  echo.
  echo # ==========================================
  echo # Frontend Configuration (.env)
  echo # ==========================================
  echo VITE_BACKEND_HOST=%DB_HOST%
  echo VITE_BACKEND_PORT=%BACKEND_PORT%
  echo VITE_API_BASE_URL=http://%DB_HOST%:%BACKEND_PORT%
  echo VITE_WS_URL=ws://%DB_HOST%:%WS_PORT%
) > .env

echo.
echo Configuration successfully written to .env!
echo.
pause
