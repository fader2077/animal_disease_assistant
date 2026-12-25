# 🐾 動物用藥專家系統 - RAG 專案

一個基於 RAG (Retrieval-Augmented Generation) 架構的動物用藥諮詢專家系統，使用本地 LLM (Ollama) 和 FAISS 向量資料庫，提供準確、有據可查的藥品資訊查詢服務。

## 📋 目錄

- [專案特色](#專案特色)
- [系統架構](#系統架構)
- [技術棧](#技術棧)
- [安裝指南](#安裝指南)
- [使用說明](#使用說明)
- [關鍵工具與實作方法](#關鍵工具與實作方法)
- [RAG 核心提示詞](#rag-核心提示詞)
- [專案結構](#專案結構)
- [效能評估](#效能評估)

## ✨ 專案特色

### 核心功能
- ✅ **基於 RAG 架構**：結合檢索與生成，確保答案有據可查
- ✅ **本地化部署**：使用 Ollama 運行 LLM，無需依賴雲端 API
- ✅ **防止幻覺**：嚴格限制 AI 只能根據知識庫回答
- ✅ **來源可追溯**：每個答案都顯示參考來源
- ✅ **友善介面**：使用 Streamlit 提供直觀的 Web UI
- ✅ **效能評估**：內建 cosine similarity 評估系統

### 🆕 進階功能（RAG 透明化）
- 🔍 **顯示檢索上下文**：完整展示 RAG 從知識庫檢索到的文本片段
- 🎛️ **動態參數調整**：即時調整 Temperature、Top-K、提示詞
- 📊 **效能統計顯示**：展示檢索時間、生成時間、吞吐量
- 🐛 **完整 Prompt 顯示**：除錯模式下查看發送給 LLM 的完整提示詞
- 📤 **對話匯出功能**：一鍵匯出完整對話紀錄（含參數和統計）
- 📋 **一鍵複製答案**：快速複製 AI 回答到剪貼簿
- 🤖 **多模型切換**：支援切換不同 Ollama 模型並比較效能

> 💡 **詳細功能說明請參考：** [FEATURES_GUIDE.md](FEATURES_GUIDE.md)

## 🏗️ 系統架構

```
使用者問題
    ↓
[Streamlit Web UI]
    ↓
[Query Processing]
    ↓
[FAISS 向量檢索] ← [知識庫向量]
    ↓
[相關文件片段]
    ↓
[Prompt Template + Context]
    ↓
[Ollama LLM (deepseek-r1:8b)]
    ↓
[生成答案 + 來源]
    ↓
[顯示結果]
```

## 🛠️ 技術棧

| 階段 | 工具/技術 | 用途 |
|------|----------|------|
| **資料攝入** | LangChain DirectoryLoader | 批次讀取知識庫檔案 |
| | RecursiveCharacterTextSplitter | 文件切割 (chunk_size=256, overlap=32) |
| | OllamaEmbeddings | 文字向量化 (bge-m3) |
| | FAISS | 向量索引建立與儲存 |
| **查詢處理** | FAISS | 向量相似度搜尋 |
| | Ollama (deepseek-r1:8b) | 本地 LLM 推論 |
| | PromptTemplate | 結構化提示詞 |
| | RetrievalQA | RAG 管線整合 |
| **使用者介面** | Streamlit | Web UI |
| | Session State | 對話歷史管理 |
| **效能評估** | scikit-learn | Cosine similarity 計算 |

## 📦 安裝指南

### 1. 環境需求

- Python 3.9+
- Ollama (用於運行本地 LLM)
- 至少 8GB RAM (建議 16GB)

### 2. 安裝 Ollama

```bash
# Windows / Linux / macOS
# 訪問 https://ollama.com/download 下載安裝

# 驗證安裝
ollama --version
```

### 3. 下載所需模型

```bash
# 下載 LLM 模型
ollama pull deepseek-r1:8b-llama-distill-q4_K_M

# 下載嵌入模型
ollama pull bge-m3
```

### 4. 安裝 Python 相依套件

```bash
# 克隆或下載專案後
cd rag_animal_medication

# 建立虛擬環境 (推薦)
python -m venv venv

# 啟動虛擬環境
# Windows
venv\Scripts\activate
# Linux/macOS
source venv/bin/activate

# 安裝相依套件
pip install -r requirements.txt
```

## 🚀 使用說明

### 步驟 1: 準備知識庫

將動物用藥資料放入 `knowledge_base` 資料夾：

```
knowledge_base/
├── animal_drugs.txt      # 已包含範例資料
└── [其他 .txt 檔案]      # 可添加更多資料
```

### 步驟 2: 建立 FAISS 索引

```bash
python ingest.py
```

執行後會看到：
```
📚 Step 1: 載入文件...
✅ 成功載入 X 個文件
✂️ Step 2: 切割文件...
✅ 文件已切割成 Y 個片段
🔢 Step 3: 建立嵌入向量...
✅ 嵌入模型已初始化
🗄️ Step 4: 建立 FAISS 索引...
✅ FAISS 索引已建立
💾 Step 5: 儲存索引...
✅ 索引已成功儲存
```

### 步驟 3: 測試 RAG Chain (可選)

```bash
python chain.py
```

這會執行內建的測試問題並顯示結果。

### 步驟 4: 啟動 Web 介面

```bash
streamlit run app.py
```

瀏覽器會自動開啟 `http://localhost:8501`

### 步驟 5: 效能評估 (可選)

```bash
python evaluate.py
```

會顯示系統回答與標準答案的相似度評分。

## 🔧 關鍵工具與具體實作方法

### 階段一：建立 FAISS 索引庫 (Ingestion)

#### 工具: LangChain DirectoryLoader
**實作方法**: 
```python
from langchain_community.document_loaders import DirectoryLoader

loader = DirectoryLoader(
    "knowledge_base", 
    glob="**/*.txt"
)
documents = loader.load()
```

#### 工具: RecursiveCharacterTextSplitter
**實作方法**:
```python
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=256,      # 依據 re.pdf (p.10) 規劃
    chunk_overlap=32,    # 重疊大小
    separators=["\n\n", "\n", "。", "，", " ", ""]
)
chunks = text_splitter.split_documents(documents)
```

#### 工具: OllamaEmbeddings
**實作方法**:
```python
from langchain_community.embeddings import OllamaEmbeddings

embeddings = OllamaEmbeddings(model="bge-m3")
```

#### 工具: FAISS
**實作方法**:
```python
from langchain_community.vectorstores import FAISS

db = FAISS.from_documents(chunks, embeddings)
db.save_local("faiss_index")
```

### 階段二：建構 RAG 查詢管線 (Chain)

#### 工具: FAISS (載入)
**實作方法**:
```python
db = FAISS.load_local(
    "faiss_index",
    embeddings,
    allow_dangerous_deserialization=True
)
```

#### 工具: Ollama LLM
**實作方法**:
```python
from langchain_community.llms import Ollama

llm = Ollama(
    model="deepseek-r1:8b-llama-distill-q4_K_M",
    temperature=0.1  # 降低隨機性
)
```

#### 工具: PromptTemplate
**實作方法**:
```python
from langchain.prompts import PromptTemplate

prompt = PromptTemplate(
    template=PROMPT_TEMPLATE,
    input_variables=["context", "question"]
)
```

#### 工具: RetrievalQA
**實作方法**:
```python
from langchain.chains import RetrievalQA

qa_chain = RetrievalQA.from_chain_type(
    llm=llm,
    chain_type="stuff",
    retriever=db.as_retriever(search_kwargs={"k": 5}),
    return_source_documents=True,
    chain_type_kwargs={"prompt": prompt}
)
```

### 階段三：建立 Web 介面 (UI)

#### 工具: Streamlit
**實作方法**:
```python
import streamlit as st

# 快取 RAG Chain
@st.cache_resource
def load_rag_chain():
    return get_chain()

# 儲存對話歷史
if "messages" not in st.session_state:
    st.session_state.messages = []

# 聊天介面
if prompt := st.chat_input("請輸入問題..."):
    response = qa_chain.invoke({"query": prompt})
    st.markdown(response['result'])
```

### 階段四：效能評估 (Evaluation)

#### 工具: scikit-learn cosine_similarity
**實作方法**:
```python
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

# 將答案轉為向量
vec1 = np.array(embeddings.embed_query(answer1)).reshape(1, -1)
vec2 = np.array(embeddings.embed_query(answer2)).reshape(1, -1)

# 計算相似度
similarity = cosine_similarity(vec1, vec2)[0][0]
```

## 💬 RAG 核心提示詞

這是控制 LLM 行為、防止產生幻覺、並確保回答嚴謹性的關鍵提示詞：

```
[INST]
你是一個專業、嚴謹的動物用藥專家助理。
請只根據下方提供的「上下文」來回答「使用者的問題」。
如果「上下文」中沒有足夠資訊回答問題，請直接說「根據我現有的資料，無法回答這個問題。」
絕對不可以捏造「上下文」中不存在的資訊。

上下文:
{context}

使用者的問題:
{question}
[/INST]
```

### 提示詞設計原則

1. **明確角色定位**：定義為「專業、嚴謹的專家助理」
2. **嚴格限制來源**：「只根據上下文回答」
3. **處理未知情況**：明確指示如何回應無法回答的問題
4. **禁止捏造**：直接禁止產生幻覺內容

## 📁 專案結構

```
rag_animal_medication/
│
├── knowledge_base/              # 知識庫資料夾
│   └── animal_drugs.txt        # 動物用藥資料
│
├── faiss_index/                # FAISS 向量索引 (執行 ingest.py 後生成)
│   ├── index.faiss
│   └── index.pkl
│
├── ingest.py                   # 索引建立程式
├── chain.py                    # RAG 查詢管線
├── app.py                      # Streamlit Web 介面
├── evaluate.py                 # 效能評估程式
│
├── requirements.txt            # Python 相依套件
└── README.md                   # 專案說明文件 (本檔案)
```

## 📊 效能評估

### 評估方法

系統使用 **Cosine Similarity** 來評估答案品質：

1. 準備標準答案 (Ground Truth)
2. 獲取系統生成的答案
3. 使用 `OllamaEmbeddings` 將兩者轉為向量
4. 計算向量間的餘弦相似度 (0-1)

### 評級標準

| 相似度範圍 | 評級 | 說明 |
|-----------|------|------|
| ≥ 0.8 | ⭐⭐⭐⭐⭐  優秀 | 答案高度準確 |
| 0.6 - 0.8 | ⭐⭐⭐⭐ 良好 | 答案基本正確 |
| 0.4 - 0.6 | ⭐⭐⭐ 普通 | 答案部分正確 |
| 0.2 - 0.4 | ⭐⭐ 待改進 | 答案相關性較低 |
| < 0.2 | ⭐ 需改進 | 答案不相關 |

### 執行評估

```bash
python evaluate.py
```

輸出範例：
```
📊 評估總結報告
══════════════════════════════════════
✅ 測試總數：4
📈 平均相似度：0.7325 (73.25%)

📋 評級分布：
   優秀：2 個
   良好：2 個
```

## 🔍 使用範例

### 範例問題

1. **藥品資訊查詢**
   - "效美素-100 的適應症是什麼？"
   - "安止可乾粉注射劑的主要成分是什麼？"

2. **疾病治療查詢**
   - "哪些藥品可以治療豬的呼吸道疾病？"
   - "治療雞的慢性呼吸器病可以用什麼藥？"

3. **劑型包裝查詢**
   - "富利可散-2 的劑型和包裝規格？"

### 系統回應特點

- ✅ 基於知識庫資料回答
- ✅ 顯示參考來源
- ✅ 遇到無法回答的問題會明確告知
- ✅ 不會捏造不存在的資訊

## ⚙️ 參數調整

### 文件切割參數 (ingest.py)

```python
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=256,      # 增大可保留更多上下文
    chunk_overlap=32,    # 增大可提高連貫性
)
```

### 檢索參數 (chain.py)

```python
retriever=db.as_retriever(
    search_kwargs={"k": 5}  # 調整返回文件數量
)
```

### LLM 參數 (chain.py)

```python
llm = Ollama(
    model="deepseek-r1:8b-llama-distill-q4_K_M",
    temperature=0.1  # 0.0-1.0, 越低越保守
)
```

## 🐛 疑難排解

### 問題 1: Ollama 連接失敗

**解決方案**:
```bash
# 確認 Ollama 服務運行
ollama list

# 重啟 Ollama 服務
# Windows: 從工作管理員重啟
# Linux/macOS: 重新啟動應用程式
```

### 問題 2: 模型未找到

**解決方案**:
```bash
# 下載所需模型
ollama pull deepseek-r1:8b-llama-distill-q4_K_M
ollama pull bge-m3
```

### 問題 3: 記憶體不足

**解決方案**:
- 減少 `chunk_size` 參數
- 減少檢索的文件數量 `k`
- 使用更小的模型 (如 `llama3:8b`)

## 📝 授權聲明

本專案僅供學習與研究使用。

**重要提醒**:
- ⚠️ 本系統提供的資訊僅供參考
- ⚠️ 實際用藥請務必諮詢專業獸醫師
- ⚠️ 不可將本系統用於醫療診斷或治療決策

## 🤝 貢獻

歡迎提交 Issue 和 Pull Request！

## 📧 聯絡方式

如有問題或建議，歡迎透過 GitHub Issues 聯繫。

---

**Made with ❤️ for Animal Health**
