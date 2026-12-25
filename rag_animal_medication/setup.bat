@echo off
REM 動物用藥專家系統 - 自動安裝腳本 (Windows)
echo ========================================
echo 動物用藥專家系統 - 安裝程式
echo ========================================
echo.

REM 檢查 Python
echo [1/4] 檢查 Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [錯誤] 未找到 Python！請先安裝 Python 3.11
    pause
    exit /b 1
)
echo [✓] Python 已安裝
echo.

REM 檢查 Ollama
echo [2/4] 檢查 Ollama...
ollama --version >nul 2>&1
if errorlevel 1 (
    echo [警告] 未找到 Ollama！
    echo 請訪問 https://ollama.com/download 安裝 Ollama
    pause
    exit /b 1
)
echo [✓] Ollama 已安裝
echo.

REM 安裝 Python 套件
echo [3/4] 安裝 Python 相依套件...
pip install -r requirements.txt
if errorlevel 1 (
    echo [錯誤] 套件安裝失敗！
    pause
    exit /b 1
)
echo [✓] Python 套件安裝完成
echo.

REM 下載 Ollama 模型
echo [4/4] 下載 Ollama 模型...
echo 正在下載 deepseek-r1:8b-llama-distill-q4_K_M 模型（約 4.9GB）...
ollama pull deepseek-r1:8b-llama-distill-q4_K_M
if errorlevel 1 (
    echo [錯誤] deepseek-r1:8b-llama-distill-q4_K_M 模型下載失敗！
    pause
    exit /b 1
)
echo.
echo 正在下載 bge-m3 模型（約 1.2GB）...
ollama pull bge-m3
if errorlevel 1 (
    echo [錯誤] bge-m3 模型下載失敗！
    pause
    exit /b 1
)
echo.
echo 正在下載 qwen3:8b 模型（約 5.2GB，代理模式使用）...
ollama pull qwen3:8b
if errorlevel 1 (
    echo [錯誤] qwen3:8b 模型下載失敗！
    pause
    exit /b 1
)
echo [✓] 模型下載完成
echo.

echo ========================================
echo 安裝完成！
echo ========================================
echo.
echo 執行以下命令啟動系統：
echo   cd backend
echo   python -m uvicorn main_v4:app --host 127.0.0.1 --port 8002
echo 再用瀏覽器開啟 http://localhost:8002/app
echo.
pause
