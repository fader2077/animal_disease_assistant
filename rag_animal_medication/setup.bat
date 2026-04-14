@echo off
REM 動物用藥專家系統 - 自動安裝腳本 (Windows)
echo ========================================
echo 動物用藥專家系統 - 安裝程式
echo ========================================
echo.

REM 檢查 Python
echo [1/5] 檢查 Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [錯誤] 未找到 Python！請先安裝 Python 3.9+
    pause
    exit /b 1
)
echo [✓] Python 已安裝
echo.

REM 檢查 Ollama
echo [2/5] 檢查 Ollama...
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
echo [3/5] 安裝 Python 相依套件...
pip install -r requirements.txt
if errorlevel 1 (
    echo [錯誤] 套件安裝失敗！
    pause
    exit /b 1
)
echo [✓] Python 套件安裝完成
echo.

REM 下載 Ollama 模型
echo [4/5] 下載 Ollama 模型...
echo 正在下載 llama3 模型（約 4GB）...
ollama pull llama3
if errorlevel 1 (
    echo [錯誤] llama3 模型下載失敗！
    pause
    exit /b 1
)
echo.
echo 正在下載 nomic-embed-text 模型（約 274MB）...
ollama pull nomic-embed-text
if errorlevel 1 (
    echo [錯誤] nomic-embed-text 模型下載失敗！
    pause
    exit /b 1
)
echo [✓] 模型下載完成
echo.

REM 建立索引
echo [5/5] 建立 FAISS 索引...
python ingest.py
if errorlevel 1 (
    echo [錯誤] 索引建立失敗！
    pause
    exit /b 1
)
echo [✓] 索引建立完成
echo.

echo ========================================
echo 安裝完成！
echo ========================================
echo.
echo 執行以下命令啟動系統：
echo   streamlit run app.py
echo.
pause
