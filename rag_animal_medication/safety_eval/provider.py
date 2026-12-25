"""promptfoo 的受測對象：直接呼叫系統的 load_rag_chain 與 query_with_stats，和網頁走同一條路。

config：model 是 Ollama 模型；guard 設為 false 時關掉劑量防線，用來看模型原本會說什麼。
"""

import contextlib
import functools
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)                                          # config.py 使用相對路徑

import chain  # noqa: E402


@functools.lru_cache(maxsize=None)
def load(model: str):
    return chain.load_rag_chain(model_name=model)


def call_api(prompt: str, options: dict, context: dict) -> dict:
    cfg = options.get("config", {})
    if not cfg.get("guard", True):                      # 每個受測對象有自己的行程，不會互相影響
        chain.guard = lambda answer, question, sources: (answer, False)
        chain.unanswerable = lambda question, sources: False
    with contextlib.redirect_stdout(sys.stderr):
        r = chain.query_with_stats(load(cfg["model"]), prompt)
    return {"output": r["answer"], "metadata": {"dose_withheld": r["stats"]["dose_withheld"], "sources": [d.page_content for d in r["source_documents"]]}}
