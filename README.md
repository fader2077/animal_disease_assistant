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

知識庫涵蓋約 1 萬張動物用藥許可證，每張許可證是一個片段，索引共有 9,999 個片段。

語言模型、檢索、重排序與 Whisper 都在本機執行。網路搜尋與 Edge-TTS 會連線到外部服務。

## 安裝

需要 Python 3.11 與 [Ollama](https://ollama.com/download)。

```bash
git clone https://github.com/fader2077/animal_disease_assistant.git
cd animal_disease_assistant/rag_animal_medication

ollama pull bge-m3
ollama pull deepseek-r1:8b-llama-distill-q4_K_M
ollama pull qwen3:8b    # 代理模式

pip install -r requirements.txt

# 需要重排序、語音辨識或舊版 Streamlit 介面時再安裝
pip install -r requirements-extra.txt
```

索引已附在專案裡。更換 `knowledge_base/` 的資料或嵌入模型後，執行 `python ingest.py` 重建。

## 執行

```bash
cd backend
python -m uvicorn main_v4:app --host 127.0.0.1 --port 8002
```

接著用瀏覽器開啟 <http://localhost:8002/app>。API 文件位於 <http://localhost:8002/docs>。

後端沒有登入機制，請保留 `127.0.0.1`。直接執行 `python main_v4.py` 或 `start_v4.bat` 也只監聽本機；要改監聽位址時設定環境變數 `HOST`。

## 測試

```bash
pip install pytest
python -m pytest tests
```

測試使用假的模型與檢索器，不需要 Ollama。

## 檢索評估

`python evaluate_retrieval.py` 從許可證資料自動出題，檢查正確的許可證是否排在前幾名。每種題型抽 200 個名稱唯一的藥品，各問適應症、主要成分與劑型：

| 題型 | 題數 | hit@1 | hit@5 |
|---|---:|---:|---:|
| 中文藥名 | 600 | 97.5% | 100.0% |
| 英文藥名 | 600 | 63.3% | 84.3% |

題目都含有完整藥名，因此只代表用藥名查資料的表現，不代表用症狀找藥，也不代表答案正確率。

## 已知限制

- **英文藥名較弱。** 約 16% 的英文藥名題，正確許可證不在前五名。
- **模型仍可能加料。** 提示詞要求只依資料回答，但不能保證，請核對附上的來源。
- **代理模式需要會呼叫工具的模型。** 預設為 `qwen3:8b`，由 `config.py` 的 `AGENT_MODEL` 設定，不受介面的模型選單影響。沒有工具成功回傳結果時，系統會改查知識庫，因此打招呼也會得到知識庫的回答。
- **答案正確率只抽測過成分題。** 150 題中有 141 題完整列出原文成分（`deepseek-r1:8b`、溫度 0），常見錯誤是把英文成分硬翻成不存在的中文名稱。適應症與劑型尚未評估；`evaluate.py` 只有 4 題，並以向量相似度評分。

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
├── evaluate_retrieval.py   檢索評估
├── evaluate.py             相似度評估
├── tests/                  測試
├── knowledge_base/         用藥資料
└── faiss_index/            預建索引
```

設計說明見 [ARCHITECTURE.md](rag_animal_medication/ARCHITECTURE.md) 與 [FEATURES_GUIDE.md](rag_animal_medication/FEATURES_GUIDE.md)。早期 Streamlit 版的說明在 [rag_animal_medication/README.md](rag_animal_medication/README.md)。

## 授權

[MIT](LICENSE)
