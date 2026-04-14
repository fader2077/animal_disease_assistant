# 動物用藥專家系統 - 快速開始指南

## 🚀 5 分鐘快速啟動

### Step 1: 確認環境
```bash
# 檢查 Python 版本 (需要 3.9+)
python --version

# 檢查 Ollama 是否安裝
ollama --version
```

### Step 2: 安裝模型
```bash
# 下載 LLM 模型 (約 4GB)
ollama pull llama3

# 下載嵌入模型 (約 274MB)
ollama pull nomic-embed-text
```

### Step 3: 安裝 Python 套件
```bash
cd rag_animal_medication
pip install -r requirements.txt
```

### Step 4: 建立索引
```bash
python ingest.py
```

### Step 5: 啟動 Web 介面
```bash
streamlit run app.py
```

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
