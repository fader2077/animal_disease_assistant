"""
建立 FAISS 索引庫 (Ingestion)
此檔案負責：
1. 讀取 knowledge_base 資料夾中的所有 .txt 檔案
2. 使用 RecursiveCharacterTextSplitter 切割文件
3. 使用 OllamaEmbeddings 建立嵌入向量
4. 使用 FAISS 建立向量索引並儲存到本地
"""

import os
from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.vectorstores import FAISS

# 設定路徑
KNOWLEDGE_BASE_PATH = "knowledge_base"
FAISS_INDEX_PATH = "faiss_index"

def create_vector_store():
    """建立向量資料庫"""
    
    print("📚 Step 1: 載入文件...")
    # 直接讀取 knowledge_base 裡的 .txt 檔案（避免依賴大型第三方解析套件）
    documents = []
    for root, _, files in os.walk(KNOWLEDGE_BASE_PATH):
        for fname in files:
            if fname.lower().endswith('.txt'):
                fpath = os.path.join(root, fname)
                try:
                    with open(fpath, 'r', encoding='utf-8') as f:
                        text = f.read()
                    documents.append(Document(page_content=text, metadata={"source": fpath}))
                    print(f"  - 載入: {fpath}")
                except Exception as e:
                    print(f"  Error loading file {fpath}: {e}")
    print(f"✅ 成功載入 {len(documents)} 個文件")
    
    print("\n✂️ Step 2: 切割文件...")
    # 根據 re.pdf (p.10) 的規劃：chunk_size=256, chunk_overlap=32
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=256,
        chunk_overlap=32,
        length_function=len,
        separators=["\n\n", "\n", "。", "，", " ", ""]
    )
    chunks = text_splitter.split_documents(documents)
    print(f"✅ 文件已切割成 {len(chunks)} 個片段")
    
    print("\n🔢 Step 3: 建立嵌入向量...")
    # 初始化 Ollama Embeddings (確保 Ollama 服務正在背景運行)
    embeddings = OllamaEmbeddings(model="nomic-embed-text:latest")
    print("✅ 嵌入模型已初始化：nomic-embed-text")
    
    print("\n🗄️ Step 4: 建立 FAISS 索引...")
    # 使用 FAISS 建立向量索引
    db = FAISS.from_documents(chunks, embeddings)
    print("✅ FAISS 索引已建立")
    
    print(f"\n💾 Step 5: 儲存索引到 {FAISS_INDEX_PATH}...")
    # 儲存索引到本地磁碟
    db.save_local(FAISS_INDEX_PATH)
    print("✅ 索引已成功儲存")
    
    print("\n🎉 所有步驟完成！")
    print(f"📊 統計資訊：")
    print(f"   - 文件數量：{len(documents)}")
    print(f"   - 切割片段：{len(chunks)}")
    print(f"   - 索引路徑：{FAISS_INDEX_PATH}")

if __name__ == "__main__":
    print("="*60)
    print("🐾 動物用藥專家系統 - FAISS 索引建立程式")
    print("="*60)
    
    # 檢查知識庫路徑是否存在
    if not os.path.exists(KNOWLEDGE_BASE_PATH):
        print(f"❌ 錯誤：找不到知識庫路徑 '{KNOWLEDGE_BASE_PATH}'")
        print("請確保該資料夾存在並包含 .txt 檔案")
        exit(1)
    
    # 建立 FAISS 索引目錄
    os.makedirs(FAISS_INDEX_PATH, exist_ok=True)
    
    try:
        create_vector_store()
    except Exception as e:
        print(f"\n❌ 發生錯誤：{str(e)}")
        print("\n💡 請確認：")
        print("   1. Ollama 服務是否正在運行？")
        print("   2. nomic-embed-text 模型是否已安裝？(執行: ollama pull nomic-embed-text)")
        print("   3. knowledge_base 資料夾是否包含 .txt 檔案？")
