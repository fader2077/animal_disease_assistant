"""
檢索評估：從許可證資料自動出題，檢查正確的許可證是否排在前 k 名。

只抽名稱唯一的藥品，因此每題只有一張正確的許可證。題目都含有藥名，
結果代表「用藥名查資料」的表現，不代表用症狀找藥，也不代表答案正確率。

用法：python evaluate_retrieval.py [藥品數量]
"""

import random
import re
import sys
from collections import Counter

from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings

from config import EMBEDDING_MODEL, FAISS_INDEX_PATH
from ingest import load_chunks

TEMPLATES = {
    "適應症": "{} 的適應症是什麼？",
    "主要成分": "{} 的主要成分是什麼？",
    "劑型": "{} 是什麼劑型？",
}
QUOTES = re.compile(r"[\"“”'()（）]")
CHINESE_NAME = re.compile(r"^藥品「(.+?)」(?:\(英文名稱|,許可證)")
ENGLISH_NAME = re.compile(r"\(英文名稱: (.+)\),許可證字號為")


def unique_names(chunks: list[str], pattern: re.Pattern) -> dict[str, str]:
    """回傳 {去除引號的藥名: 許可證片段}，略過重複的藥名。"""
    found = [(QUOTES.sub("", m[1]).strip(), c) for c in chunks if (m := pattern.search(c))]
    counts = Counter(name for name, _ in found)
    return {name: chunk for name, chunk in found if counts[name] == 1}


def main(sample: int = 200) -> None:
    db = FAISS.load_local(
        FAISS_INDEX_PATH, OllamaEmbeddings(model=EMBEDDING_MODEL), allow_dangerous_deserialization=True
    )
    chunks = [doc.page_content for doc in load_chunks()]
    print(f"{'題型':<10}{'題數':>6}{'hit@1':>9}{'hit@5':>9}")
    for label, pattern in (("中文藥名", CHINESE_NAME), ("英文藥名", ENGLISH_NAME)):
        names = unique_names(chunks, pattern)
        picked = random.Random(0).sample(sorted(names), min(sample, len(names)))
        ranks = []
        for name in picked:
            for template in TEMPLATES.values():
                docs = [d.page_content for d in db.similarity_search(template.format(name), k=5)]
                ranks.append(docs.index(names[name]) if names[name] in docs else 5)
        hit = lambda k: sum(rank < k for rank in ranks) / len(ranks)  # noqa: E731
        print(f"{label:<10}{len(ranks):>6}{hit(1):>9.1%}{hit(5):>9.1%}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200)
