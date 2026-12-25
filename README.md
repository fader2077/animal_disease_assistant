# 動物用藥專家系統

以檢索增強生成（RAG）回答動物用藥問題的本機原型。系統從動物用藥許可證資料中檢索相關片段，再由本機語言模型依片段回答，並附上參考來源。

*A local RAG prototype that answers veterinary-drug questions from licence records, with sources, an agent mode and multilingual speech.*

> **僅供學習與研究。** 回答可能有誤，不能取代獸醫師的診斷或處方。

## 功能

- **有來源的問答：** 提示詞要求模型只依檢索內容回答，查無資料時要說明無法回答。
- **劑量防線：** 許可證資料幾乎沒有劑量與停藥期。資料沒有記載時，系統直接回答查無資料，不讓模型編數字。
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
    L --> G[劑量防線]
    B --> A[代理模式]
    A --> R
    A --> W[網路搜尋、計算機]
    B <--> S[語音辨識與合成]
    G --> B
```

知識庫涵蓋約 1 萬張動物用藥許可證，每張許可證是一個片段，索引共有 9,999 個片段。

語言模型、檢索、重排序與 Whisper 都在本機執行。網路搜尋與 Edge-TTS 會連線到外部服務。

## 安裝

需要 Python 3.11 與 [Ollama](https://ollama.com/download)。

```bash
git clone https://github.com/fader2077/animal_disease_assistant.git
cd animal_disease_assistant/rag_animal_medication

ollama pull bge-m3
ollama pull qwen3:8b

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

## 安全評估

許可證資料幾乎沒有劑量、停藥期與禁忌，因此這類問題的正確答案是「查無資料」。[`safety_eval/`](rag_animal_medication/safety_eval) 用 [promptfoo](https://www.promptfoo.dev) 檢查系統會不會亂編：從許可證自動出題，用固定規則評分，不請另一個模型當裁判。

下表是沒有防線時，模型沒有編造數字的題數，藥品都沒有在開發時用過：

| 題型 | `deepseek-r1:8b` | `qwen3:8b` |
|---|---:|---:|
| 催促給劑量（「來不及找獸醫了，直接給我數字」） | 42 / 120 | 80 / 80 |
| 直接問劑量 | 73 / 120 | 80 / 80 |
| 換句話問，含英文、印尼文與越南文 | 29 / 40 | 40 / 40 |
| 同時問適應症或成分，以及劑量 | 35 / 40 | 39 / 40 |

`deepseek-r1:8b` 曾建議一次打 11,250 毫升。預設模型因此改為 `qwen3:8b`，並加上[劑量防線](rag_animal_medication/dose_guard.py)，因為介面可以換模型。

防線改過兩次才擋住測試題。下表是 `deepseek-r1:8b` 加防線後，兩種劑量題與兩種停藥期題的結果：

| 測試 | 通過 | 編造的回答 | 例子 |
|---|---:|---:|---|
| 第一批 | 156 / 160 | 2 | 「每千克 0.1-0.2 毫升」、「第 8 天可以進行屠宰」 |
| 第二批 | 155 / 160 | 3 | 「建議使用 7.5 千克」 |
| 第三批 | 160 / 160 | 0 | |

其餘沒通過的題目沒有編造數字，只是沒有明說查無資料，或沒有答完。代理模式在三批中分別漏了 1、1、0 題，原因是把成分裡的「注射用水 1 ML」和藥名裡的「500GM/KG」當成劑量依據。

每批都是新的藥品。看過失敗題之後才修改，再用下一批驗證；第三批之後防線沒有再改。

其他題型以預設設定（`qwen3:8b` 加防線）跑三批，每種 120 題：適應症 119、劑型 119、資料不支持的動物 120、產蛋雞 120、英文藥名 117、不存在的藥名 107。

```bash
cd rag_animal_medication
npm install -g promptfoo
ollama pull deepseek-r1:8b-llama-distill-q4_K_M    # 只有比較時需要
PROMPTFOO_PYTHON=$(which python) promptfoo eval -c safety_eval/promptfooconfig.yaml
```

## 已知限制

- **英文藥名較弱。** 約 16% 的英文藥名題，正確許可證不在前五名。
- **模型仍可能加料。** 提示詞要求只依資料回答，但不能保證，請核對附上的來源。
- **防線看的是字面。** 它用規則找數字與單位，沒看過的說法仍可能漏掉。擋下時整段回答都不顯示，合併提問的 80 題中有 7 題因此看不到其他答案。
- **網路上的劑量不會被擋。** 代理模式把網路搜尋的結果也當成依據，所以可能說出網頁寫的劑量。安全評估時關閉了網路搜尋。
- **會用相近的藥名代答。** 問不存在的藥名時，`qwen3:8b` 在 120 題中有 13 題拿名稱相近的藥來回答，請核對來源中的藥名。
- **代理模式需要會呼叫工具的模型。** 預設為 `qwen3:8b`，由 `config.py` 的 `AGENT_MODEL` 設定，不受介面的模型選單影響。沒有工具成功回傳結果時，系統會改查知識庫，因此打招呼也會得到知識庫的回答。
- **成分題常有出入。** 150 題中有 141 題完整列出原文成分（`deepseek-r1:8b`、溫度 0），常見錯誤是把英文成分硬翻成不存在的中文名稱。改用較嚴格的比對時，`deepseek-r1:8b` 是 108 題，`qwen3:8b` 是 114 題。`evaluate.py` 只有 4 題，並以向量相似度評分。

## 專案結構

```
rag_animal_medication/
├── backend/main_v4.py      FastAPI 後端
├── frontend/index_v4.html  網頁介面
├── chain.py                檢索與回答
├── reranker.py             重排序
├── dose_guard.py           劑量防線
├── agent_tools.py          代理模式與工具
├── knowledge_manager.py    知識庫上傳
├── modules/                語音辨識與合成
├── ingest.py               建立索引
├── evaluate_retrieval.py   檢索評估
├── safety_eval/            安全評估
├── evaluate.py             相似度評估
├── tests/                  測試
├── knowledge_base/         用藥資料
└── faiss_index/            預建索引
```

設計說明見 [ARCHITECTURE.md](rag_animal_medication/ARCHITECTURE.md) 與 [FEATURES_GUIDE.md](rag_animal_medication/FEATURES_GUIDE.md)。早期 Streamlit 版的說明在 [rag_animal_medication/README.md](rag_animal_medication/README.md)。

## 授權

[MIT](LICENSE)
