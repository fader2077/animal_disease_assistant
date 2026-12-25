"""
建立 FAISS 索引庫 (Ingestion)
讀取 knowledge_base 裡的 .txt 檔案，切割後以 Ollama 嵌入模型建立索引。

許可證資料以「一張許可證一個片段」切割，讓藥名與它的適應症、成分、劑型留在同一段；
其他文字則依 CHUNK_SIZE 切割。
"""

import os
import re
import sys

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import (
    CHUNK_OVERLAP,
    CHUNK_SEPARATORS,
    CHUNK_SIZE,
    EMBEDDING_MODEL,
    FAISS_INDEX_PATH,
    KNOWLEDGE_BASE_PATH,
)

# 每張許可證的第一行，例如：藥品「效美素-100」(英文名稱: ...),許可證字號為動物藥入字第F0709號。
LICENCE_START = re.compile(r"^藥品「.*,許可證字號為", re.MULTILINE)
BATCH_SIZE = 256
MAX_LICENCE = 2000  # 資料中最長的許可證約 1,400 字；更長的表示後面接了其他文字


def split_text(text: str) -> list[str]:
    """將一份文件切成片段。"""
    starts = [match.start() for match in LICENCE_START.finditer(text)]
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, separators=CHUNK_SEPARATORS
    )
    if not starts:
        return splitter.split_text(text)
    licences = [text[a:b].strip() for a, b in zip(starts, starts[1:] + [len(text)])]
    chunks = splitter.split_text(text[: starts[0]])
    for licence in licences:
        chunks += [licence] if len(licence) <= MAX_LICENCE else splitter.split_text(licence)
    return chunks


def load_chunks(path: str = KNOWLEDGE_BASE_PATH) -> list[Document]:
    """讀取資料夾中所有 .txt 檔案，回傳不重複的片段。"""
    chunks: dict[str, Document] = {}
    for root, _, files in os.walk(path):
        for name in sorted(files):
            if name.lower().endswith(".txt"):
                source = os.path.join(root, name)
                try:
                    with open(source, encoding="utf-8-sig") as f:
                        text = f.read()
                except (OSError, UnicodeDecodeError) as e:
                    print(f"⚠️ 略過 {source}：{e}（檔案必須是 UTF-8）")
                    continue
                for chunk in split_text(text):
                    chunks.setdefault(chunk, Document(page_content=chunk, metadata={"source": source}))
    return list(chunks.values())


def create_vector_store() -> None:
    """建立向量索引並存到 FAISS_INDEX_PATH。"""
    chunks = load_chunks()
    if not chunks:
        raise RuntimeError(f"'{KNOWLEDGE_BASE_PATH}' 裡沒有可用的 .txt 檔案")
    print(f"✂️ 共 {len(chunks)} 個片段，使用 {EMBEDDING_MODEL} 建立索引...")

    db = FAISS.from_documents(chunks[:BATCH_SIZE], OllamaEmbeddings(model=EMBEDDING_MODEL))
    for i in range(BATCH_SIZE, len(chunks), BATCH_SIZE):
        db.add_documents(chunks[i : i + BATCH_SIZE])
        print(f"   {min(i + BATCH_SIZE, len(chunks))}/{len(chunks)}", end="\r", flush=True)

    db.save_local(FAISS_INDEX_PATH)
    print(f"\n💾 索引已儲存到 {FAISS_INDEX_PATH}")


if __name__ == "__main__":
    try:
        create_vector_store()
    except Exception as e:
        print(f"\n❌ 發生錯誤：{e}")
        print(f"請確認 Ollama 正在執行，並已下載模型：ollama pull {EMBEDDING_MODEL}")
        sys.exit(1)
