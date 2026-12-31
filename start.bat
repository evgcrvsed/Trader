@echo off
chcp 65001 >nul
setlocal
title Trader
cd /d "%~dp0"

where git >nul 2>&1
if errorlevel 1 (
    echo Не найден git. Установи его: https://git-scm.com/download/win
    pause
    exit /b 1
)

docker info >nul 2>&1
if errorlevel 1 (
    echo Запускаю Docker Desktop...
    docker desktop start
)
docker info >nul 2>&1
if errorlevel 1 (
    echo Docker не отвечает. Установи или открой Docker Desktop и запусти этот файл ещё раз.
    pause
    exit /b 1
)

if not exist docker-compose.yml (
    if not exist Trader git clone https://github.com/evgcrvsed/Trader.git Trader
    cd Trader
)
if not exist docker-compose.yml (
    echo Не удалось скачать проект с GitHub, причина выше.
    pause
    exit /b 1
)

rem Обновление может заменить и сам этот файл, поэтому дальше всё одним блоком: cmd читает его целиком.
(
    git pull --ff-only
    if errorlevel 1 echo Обновиться с GitHub не вышло, запускаю ту версию, что уже есть.

    docker compose up -d --build
    if errorlevel 1 (
        echo Запустить не получилось, причина выше.
        pause
        exit /b 1
    )

    echo.
    echo Готово. Кабинет: http://localhost:8321
    echo Он работает в фоне, это окно можно закрыть. Остановить: docker compose -p trader stop
    timeout /t 3 >nul
    start http://localhost:8321
    exit /b
)
