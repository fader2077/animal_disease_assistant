#!/bin/bash
# 動物用藥專家系統 - 自動安裝腳本 (Linux/macOS)

echo "========================================"
echo "動物用藥專家系統 - 安裝程式"
echo "========================================"
echo ""

# 檢查 Python
echo "[1/4] 檢查 Python..."
if ! command -v python3 &> /dev/null; then
    echo "[錯誤] 未找到 Python！請先安裝 Python 3.11"
    exit 1
fi
echo "[✓] Python 已安裝"
echo ""

# 檢查 Ollama
echo "[2/4] 檢查 Ollama..."
if ! command -v ollama &> /dev/null; then
    echo "[警告] 未找到 Ollama！"
    echo "請訪問 https://ollama.com/download 安裝 Ollama"
    exit 1
fi
echo "[✓] Ollama 已安裝"
echo ""

# 安裝 Python 套件
echo "[3/4] 安裝 Python 相依套件..."
pip3 install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "[錯誤] 套件安裝失敗！"
    exit 1
fi
echo "[✓] Python 套件安裝完成"
echo ""

# 下載 Ollama 模型
echo "[4/4] 下載 Ollama 模型..."
echo "正在下載 deepseek-r1:8b-llama-distill-q4_K_M 模型（約 4.9GB）..."
ollama pull deepseek-r1:8b-llama-distill-q4_K_M
if [ $? -ne 0 ]; then
    echo "[錯誤] deepseek-r1:8b-llama-distill-q4_K_M 模型下載失敗！"
    exit 1
fi
echo ""
echo "正在下載 bge-m3 模型（約 1.2GB）..."
ollama pull bge-m3
if [ $? -ne 0 ]; then
    echo "[錯誤] bge-m3 模型下載失敗！"
    exit 1
fi
echo ""
echo "正在下載 qwen3:8b 模型（約 5.2GB，代理模式使用）..."
ollama pull qwen3:8b
if [ $? -ne 0 ]; then
    echo "[錯誤] qwen3:8b 模型下載失敗！"
    exit 1
fi
echo "[✓] 模型下載完成"
echo ""

echo "========================================"
echo "安裝完成！"
echo "========================================"
echo ""
echo "執行以下命令啟動系統："
echo "  cd backend"
echo "  python3 -m uvicorn main_v4:app --host 127.0.0.1 --port 8002"
echo "再用瀏覽器開啟 http://localhost:8002/app"
echo ""
