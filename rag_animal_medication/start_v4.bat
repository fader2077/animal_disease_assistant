@echo off
chcp 65001 >nul
title 動物用藥專家系統 V4 啟動器

echo.
echo ========================================
echo   動物用藥專家系統 V4 啟動器
echo   Advanced RAG with Reranker + Agent
echo ========================================
echo.

REM 啟動後端 (在新視窗)
echo [1/2] 啟動後端服務 (Port 8002)...
start "RAG V4 Backend" powershell -NoExit -Command "cd backend; python main_v4.py"

REM 等待 2 秒讓後端啟動
timeout /t 2 /nobreak >nul

REM 開啟前端
echo [2/2] 開啟前端介面...
start "" "http://localhost:8002/app"

echo.
echo ========================================
echo   V4 系統已啟動！
echo ========================================
echo.
echo   後端: http://localhost:8002
echo   前端: 已在瀏覽器開啟
echo   API 文檔: http://localhost:8002/docs
echo.
echo   新功能:
echo   - [V4] Reranker 重排序
echo   - [V4] Agent 多工具 (RAG + Web + Calculator)
echo   - [V4] 動態知識庫上傳
echo.
echo ========================================
echo.

pause
