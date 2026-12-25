# 動物用藥專家系統 - 快速開始指南

## 🚀 5 分鐘快速啟動

### Step 1: 確認環境
```bash
# 檢查 Python 版本 (需要 3.11)
python --version

# 檢查 Ollama 是否安裝
ollama --version
```

### Step 2: 安裝模型
```bash
# 回答問題的模型 (約 4.9GB)
ollama pull deepseek-r1:8b-llama-distill-q4_K_M

# 嵌入模型 (約 1.2GB)
ollama pull bge-m3

# 代理模式的模型 (約 5.2GB)
ollama pull qwen3:8b
```

### Step 3: 安裝 Python 套件
```bash
cd rag_animal_medication
pip install -r requirements.txt
```

### Step 4: 啟動
```bash
cd backend
python -m uvicorn main_v4:app --host 127.0.0.1 --port 8002
```

接著用瀏覽器開啟 <http://localhost:8002/app>。

索引已附在專案裡。更換 `knowledge_base/` 的資料或嵌入模型後，才需要執行 `python ingest.py` 重建。

## 🎯 測試問題

複製這些問題到系統中測試：

```
1. 效美素-100 的適應症是什麼？
2. 哪些藥品可以治療豬的呼吸道疾病？
3. 安止可乾粉注射劑的主要成分是什麼？
4. 富利可散-2 的劑型和包裝規格？
```

## ⚠️ 常見問題

### Q: Ollama 服務未運行
A: 重新啟動 Ollama 應用程式

### Q: 模型下載失敗
A: 檢查網路連線，使用 VPN 或代理

### Q: 記憶體不足
A: 關閉其他應用程式，或使用更小的模型

## 📚 更多資訊

詳細文件請參考 `README.md`
