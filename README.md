# 動物用藥專家系統

以檢索增強生成（RAG）回答動物用藥問題的本機原型。系統從動物用藥許可證資料中檢索相關片段，再由本機語言模型依片段回答，並附上參考來源。

*A local RAG prototype that answers veterinary-drug questions from licence records, with sources, an agent mode and multilingual speech.*

> **僅供學習與研究。** 回答可能有誤，不能取代獸醫師的診斷或處方。

## 功能

- **有來源的問答：** 提示詞要求模型只依檢索內容回答，查無資料時要說明無法回答。
- **重排序：** 可選用 `BAAI/bge-reranker-base` 重新排序檢索結果。
- **代理模式：** 由模型選擇知識庫查詢、網路搜尋或計算機。
- **語音：** Whisper 語音辨識，Edge-TTS 或 XTTS-v2 語音合成，介面涵蓋中文、英文、印尼語、越南語與菲律賓語。
- **知識庫上傳：** 執行中可加入新文件，不必重啟服務。
- **對話紀錄：** 以 SQLite 儲存，可重新命名與刪除。

## 架構

```mermaid
flowchart LR
    U[網頁介面] --> B[FastAPI 後端]
    B --> R[FAISS 檢索]
    R --> K[(用藥知識庫)]
    R --> X[重排序（可選）]
    X --> L[Ollama 本機模型]
    B --> A[代理模式]
    A --> R
    A --> W[網路搜尋、計算機]
    B <--> S[語音辨識與合成]
    L --> B
```

知識庫涵蓋約 1 萬張動物用藥許可證，索引共有 16,769 個片段。

語言模型、檢索、重排序與 Whisper 都在本機執行。網路搜尋與 Edge-TTS 會連線到外部服務。

## 安裝

需要 Python 3.11 與 [Ollama](https://ollama.com/download)。

```bash
git clone https://github.com/fader2077/animal_disease_assistant.git
cd animal_disease_assistant/rag_animal_medication

ollama pull nomic-embed-text
ollama pull deepseek-r1:8b-llama-distill-q4_K_M

pip install "langchain>=1.2" langchain-community langchain-ollama langchain-text-splitters \
    langgraph faiss-cpu fastapi "uvicorn[standard]" python-multipart sqlalchemy \
    duckduckgo-search ddgs transformers torch edge-tts

# 需要語音辨識時再安裝
pip install faster-whisper
```

程式已改用 LangChain 1.x，但 `requirements.txt` 仍鎖在舊版，因此請用上面的指令安裝。

## 執行

```bash
cd backend
python -m uvicorn main_v4:app --host 127.0.0.1 --port 8002
```

接著用瀏覽器開啟 `frontend/index_v4.html`。API 文件位於 <http://localhost:8002/docs>。

後端沒有登入機制，請保留 `127.0.0.1`。直接執行 `python main_v4.py` 或 `start_v4.bat` 會監聽所有網路介面。

## 已知問題

- **附帶的索引需要重建。** 索引建立時的向量沒有正規化，新版 Ollama 則會輸出正規化向量，兩者混用會讓不同問題都檢索到同一批無關片段。
- **`ingest.py` 尚未支援 LangChain 1.x。** 它仍使用已移除的 `langchain.schema`，重建索引前需要先更新匯入路徑。
- **中文藥名的檢索偏弱。** 即使修正向量長度，`nomic-embed-text` 仍常把正確片段排在前五名之外。
- **尚無正式評估結果。** `evaluate.py` 只有 4 題，並以向量相似度評分，不等於答案正確率。

## 專案結構

```
rag_animal_medication/
├── backend/main_v4.py      FastAPI 後端
├── frontend/index_v4.html  網頁介面
├── chain.py                檢索與回答
├── reranker.py             重排序
├── agent_tools.py          代理模式與工具
├── knowledge_manager.py    知識庫上傳
├── modules/                語音辨識與合成
├── ingest.py               建立索引
├── evaluate.py             相似度評估
├── knowledge_base/         用藥資料
└── faiss_index/            預建索引
```

設計說明見 [ARCHITECTURE.md](rag_animal_medication/ARCHITECTURE.md) 與 [FEATURES_GUIDE.md](rag_animal_medication/FEATURES_GUIDE.md)。早期 Streamlit 版的說明在 [rag_animal_medication/README.md](rag_animal_medication/README.md)。

## 授權

[MIT](LICENSE)
