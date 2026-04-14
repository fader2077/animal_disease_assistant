#!/bin/bash
# 動物用藥專家系統 - 自動安裝腳本 (Linux/macOS)

echo "========================================"
echo "動物用藥專家系統 - 安裝程式"
echo "========================================"
echo ""

# 檢查 Python
echo "[1/5] 檢查 Python..."
if ! command -v python3 &> /dev/null; then
    echo "[錯誤] 未找到 Python！請先安裝 Python 3.9+"
    exit 1
fi
echo "[✓] Python 已安裝"
echo ""

# 檢查 Ollama
echo "[2/5] 檢查 Ollama..."
if ! command -v ollama &> /dev/null; then
    echo "[警告] 未找到 Ollama！"
    echo "請訪問 https://ollama.com/download 安裝 Ollama"
    exit 1
fi
echo "[✓] Ollama 已安裝"
echo ""

# 安裝 Python 套件
echo "[3/5] 安裝 Python 相依套件..."
pip3 install -r requirements.txt
if [ $? -ne 0 ]; then
    echo "[錯誤] 套件安裝失敗！"
    exit 1
fi
echo "[✓] Python 套件安裝完成"
echo ""

# 下載 Ollama 模型
echo "[4/5] 下載 Ollama 模型..."
echo "正在下載 llama3 模型（約 4GB）..."
ollama pull llama3
if [ $? -ne 0 ]; then
    echo "[錯誤] llama3 模型下載失敗！"
    exit 1
fi
echo ""
echo "正在下載 nomic-embed-text 模型（約 274MB）..."
ollama pull nomic-embed-text
if [ $? -ne 0 ]; then
    echo "[錯誤] nomic-embed-text 模型下載失敗！"
    exit 1
fi
echo "[✓] 模型下載完成"
echo ""

# 建立索引
echo "[5/5] 建立 FAISS 索引..."
python3 ingest.py
if [ $? -ne 0 ]; then
    echo "[錯誤] 索引建立失敗！"
    exit 1
fi
echo "[✓] 索引建立完成"
echo ""

echo "========================================"
echo "安裝完成！"
echo "========================================"
echo ""
echo "執行以下命令啟動系統："
echo "  streamlit run app.py"
echo ""
