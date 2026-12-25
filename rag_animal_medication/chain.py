"""
RAG 查詢管線 (Chain)
此檔案負責：
1. 載入 FAISS 向量索引
2. 初始化本地 LLM 模型 (Ollama)
3. 建立包含嚴格限制的提示詞模板
4. 串聯 RetrievalQA chain
5. 提供進階查詢功能（自訂參數、效能統計）
6. [V4] 整合 Reranker 重排序模型
7. [V5] 口語化提示詞 + 反轉錄防偵測
"""

import time
import re
import os
from typing import Dict, List, Tuple, Optional
from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings, OllamaLLM
from langchain_core.prompts import PromptTemplate
from langchain_core.documents import Document
from config import EMBEDDING_MODEL, LLM_MAX_TOKENS, LLM_MODEL, LLM_TEMPERATURE, PROMPT_TEMPLATE
from dose_guard import NOTICE, guard, unanswerable

# 設定路徑
FAISS_INDEX_PATH = "faiss_index"

def clean_latex_symbols(text: str) -> str:
    """
    清理 LaTeX 數學符號和特殊格式標記
    
    Args:
        text: 原始文字
        
    Returns:
        清理後的文字
    """
    if not isinstance(text, str):
        return text
    
    # 處理順序很重要：先處理內層的符號，再處理外層的
    
    # 1. 先處理 \frac{分子}{分母} -> (分子/分母)
    text = re.sub(r'\\frac\{([^}]+)\}\{([^}]+)\}', r'(\1/\2)', text)
    
    # 2. 處理 \sqrt{內容} -> √內容
    text = re.sub(r'\\sqrt\{([^}]+)\}', r'√\1', text)
    
    # 3. 處理其他常見 LaTeX 命令（提取內容）
    latex_commands = [
        r'\\text\{([^}]+)\}',    # \text{} -> 內容
        r'\\mathrm\{([^}]+)\}',  # \mathrm{} -> 內容
        r'\\mathbf\{([^}]+)\}',  # \mathbf{} -> 內容
        r'\\textbf\{([^}]+)\}',  # \textbf{} -> 內容
    ]
    for pattern in latex_commands:
        text = re.sub(pattern, r'\1', text)
    
    # 4. 最後處理 \boxed{內容} -> 內容
    text = re.sub(r'\\boxed\{([^}]+)\}', r'\1', text)
    
    # 5. 移除單獨的反斜線命令（如 \alpha, \beta 等）
    text = re.sub(r'\\[a-zA-Z]+', '', text)
    
    # 6. 移除多餘的空格
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text

class RAGChain:
    """
    LCEL 封裝的 RAG 查詢鏈。
    提供與舊 RetrievalQA 相容的 .retriever 屬性與 .invoke() 介面。
    """
    def __init__(self, db, llm, prompt: PromptTemplate, retrieval_k: int):
        self.retriever = db.as_retriever(
            search_type="similarity",
            search_kwargs={"k": retrieval_k}
        )
        self.llm = llm
        self.prompt = prompt

    def invoke(self, inputs: dict) -> dict:
        """與 RetrievalQA 相同的輸入/輸出介面。"""
        question = inputs.get("query") or inputs.get("question", "")
        docs = self.retriever.invoke(question)
        context = "\n\n".join(doc.page_content for doc in docs)
        prompt_text = self.prompt.format(context=context, question=question)
        answer = self.llm.invoke(prompt_text)
        return {
            "result": answer,
            "source_documents": docs,
        }


def complete_template(template: str) -> str:
    """補上自訂提示詞缺少的佔位符，否則檢索資料或問題不會送進模型；其他大括號視為一般文字。"""
    template = template.replace("{", "{{").replace("}", "}}")
    template = template.replace("{{context}}", "{context}").replace("{{question}}", "{question}")
    if "{context}" not in template:
        template += "\n\n參考資料：\n{context}"
    if "{question}" not in template:
        template += "\n\n問題：{question}"
    return template


def load_rag_chain(
    model_name: str = LLM_MODEL,
    temperature: float = LLM_TEMPERATURE,
    retrieval_k: int = 5,
    custom_prompt: str = None,
    enable_reranker: bool = False,
    rerank_top_k: int = 3
) -> "RAGChain":
    """載入並初始化 RAG Chain（使用 LCEL，支援自訂參數）
    
    Args:
        model_name: Ollama LLM 模型名稱
        temperature: LLM 溫度參數 (0.0-1.0)
        retrieval_k: 檢索文件數量
        custom_prompt: 自訂提示詞模板（可選）
        enable_reranker: 保留參數，目前由 query_with_stats 控制
        rerank_top_k: 保留參數
    
    Returns:
        RAGChain instance
    """
    
    print("🔄 載入 RAG Chain (LCEL)...")
    
    # Step 1: 初始化 Embeddings
    print("   📊 初始化嵌入模型...")
    embeddings = OllamaEmbeddings(model=EMBEDDING_MODEL)
    
    # Step 2: 載入 FAISS 索引
    print(f"   📚 載入 FAISS 索引 from {FAISS_INDEX_PATH}...")
    db = FAISS.load_local(
        FAISS_INDEX_PATH,
        embeddings,
        allow_dangerous_deserialization=True
    )
    
    # Step 3: 初始化 LLM
    print(f"   🤖 初始化 Ollama LLM ({model_name}, temp={temperature})...")
    llm = OllamaLLM(
        model=model_name,
        temperature=temperature,
        num_ctx=8192 + 1024 * max(0, retrieval_k - 5),  # 每張許可證最長約 1,400 字
        num_predict=LLM_MAX_TOKENS
    )
    
    # Step 4: 建立提示詞模板
    print("   📝 建立提示詞模板...")
    template = complete_template(custom_prompt or PROMPT_TEMPLATE)
    prompt = PromptTemplate(
        template=template,
        input_variables=["context", "question"]
    )
    
    # Step 5: 建立 RAGChain
    print(f"   ⛓️ 建立 RAGChain (k={retrieval_k})...")
    qa_chain = RAGChain(db, llm, prompt, retrieval_k)
    
    print("✅ RAG Chain 載入完成！\n")
    return qa_chain


def query_with_stats(
    qa_chain,
    question: str,
    return_full_prompt: bool = False,
    enable_reranker: bool = False,
    rerank_top_k: int = 3
) -> Dict:
    """查詢 RAG 系統並返回詳細統計資訊
    
    Args:
        qa_chain: RetrievalQA chain 物件
        question: 使用者問題
        return_full_prompt: 是否返回完整提示詞
        enable_reranker: 是否啟用 Reranker 重排序
        rerank_top_k: Reranker 返回的 Top-K 文件數
    
    Returns:
        包含答案、來源、效能統計的字典
    """
    
    # 記錄檢索開始時間
    retrieval_start = time.time()
    
    # 手動檢索文件（用於計算檢索時間）- 使用 invoke 替代 deprecated 方法
    retriever = qa_chain.retriever
    docs = retriever.invoke(question)
    
    retrieval_time = time.time() - retrieval_start
    
    # [V4] Reranker 重排序
    rerank_time = 0
    if enable_reranker and docs:
        rerank_start = time.time()
        
        try:
            from reranker import rerank_documents
            docs = rerank_documents(question, docs, top_k=rerank_top_k)
            rerank_time = time.time() - rerank_start
            print(f"   🔄 Reranker 已啟用：{len(docs)} 份文件（耗時 {rerank_time:.3f}s）")
        except Exception as e:
            print(f"   ⚠️ Reranker 執行失敗：{str(e)}，使用原始結果")
            enable_reranker = False  # 讓統計反映實際情況
    
    # 記錄 LLM 生成開始時間
    llm_start = time.time()
    
    # 用已檢索（並重排序）的文件產生回答
    source_docs = docs
    context = "\n\n".join(doc.page_content for doc in docs)
    prompt_text = qa_chain.prompt.format(context=context, question=question)
    # 只問劑量或停藥期而資料沒有記載時，不必問模型
    answer = NOTICE if unanswerable(question, context) else qa_chain.llm.invoke(prompt_text)
    
    llm_time = time.time() - llm_start
    total_time = retrieval_time + rerank_time + llm_time
    
    # 清理答案中的 LaTeX 符號
    answer = clean_latex_symbols(answer) or "模型沒有在長度上限內答完，請再問一次。"

    # 資料沒有的劑量與停藥期不給使用者看
    answer, dose_withheld = guard(answer, question, context)
    
    # 建構完整提示詞（如果需要）
    full_prompt = prompt_text if return_full_prompt else None
    
    # 返回完整資訊
    return {
        "answer": answer,
        "source_documents": source_docs,
        "stats": {
            "retrieval_time": round(retrieval_time, 3),
            "rerank_time": round(rerank_time, 3) if enable_reranker else 0,
            "llm_time": round(llm_time, 3),
            "total_time": round(total_time, 3),
            "num_sources": len(source_docs),
            "reranker_enabled": enable_reranker,
            "dose_withheld": dose_withheld
        },
        "full_prompt": full_prompt
    }


def query(qa_chain, question: str):
    """查詢 RAG 系統（簡化版）"""
    
    print(f"❓ 問題：{question}\n")
    
    # 執行查詢
    response = qa_chain.invoke({"query": question})
    
    # 提取答案
    answer = response['result']
    
    # 清理 LaTeX 符號
    answer = clean_latex_symbols(answer)
    
    source_docs = response['source_documents']
    
    print(f"💡 答案：")
    print(f"{answer}\n")
    
    print(f"📖 參考來源 ({len(source_docs)} 個)：")
    for i, doc in enumerate(source_docs, 1):
        content = doc.page_content[:150] + "..." if len(doc.page_content) > 150 else doc.page_content
        print(f"   [{i}] {content}")
        print(f"       來源：{doc.metadata.get('source', '未知')}\n")
    
    return answer, source_docs


def get_available_models() -> List[str]:
    """獲取可用的 Ollama 模型列表"""
    try:
        import subprocess
        result = subprocess.run(['ollama', 'list'], capture_output=True, text=True)
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')[1:]  # 跳過標題行
            models = [line.split()[0] for line in lines if line.strip()]
            return models
        return []
    except Exception:
        return []


# =============================================================================
# [V5] 跨模態反轉錄防偵測
# =============================================================================

async def anti_detect_transform(text: str, lang: str = "zh") -> str:
    """
    跨模態文字自然化：text → TTS 音訊 → Whisper 反轉錄。
    經過「文字→語音→文字」二次轉換後，文字的機率分佈會趨近人類口述，
    大幅降低被 DetectGPT 等 AI 內容檢測器標記的機率。

    Args:
        text: 原始 AI 生成的文字
        lang: 語言代碼

    Returns:
        經過反轉錄後的「自然化」文字
    """
    import tempfile
    from modules.tts.tts_service import synthesize_edge
    from modules.stt.whisper_service import transcribe

    # Step 1: 文字 → 語音
    audio_path = await synthesize_edge(text, lang=lang)

    try:
        # Step 2: 語音 → 文字（反轉錄）
        result = transcribe(audio_path, source_lang=lang)
        return result["text"]
    finally:
        # 清理暫存音訊
        if os.path.exists(audio_path):
            os.remove(audio_path)


if __name__ == "__main__":
    print("="*60)
    print("🐾 動物用藥專家系統 - RAG 查詢測試")
    print("="*60 + "\n")
    
    try:
        # 載入 RAG Chain
        qa_chain = load_rag_chain()
        
        # 測試問題
        test_questions = [
            "效美素-100 的適應症是什麼？",
            "哪些藥品可以治療豬的呼吸道疾病？",
            "安止可乾粉注射劑的主要成分是什麼？",
            "請問人類可以使用這些藥品嗎？"  # 測試幻覺防止
        ]
        
        for i, question in enumerate(test_questions, 1):
            print(f"\n{'='*60}")
            print(f"測試 {i}/{len(test_questions)}")
            print(f"{'='*60}\n")
            
            # 使用進階查詢測試
            result = query_with_stats(qa_chain, question, return_full_prompt=True)
            
            print(f"💡 答案：{result['answer']}")
            print(f"\n📊 效能統計：")
            print(f"   - 檢索時間：{result['stats']['retrieval_time']} 秒")
            print(f"   - 生成時間：{result['stats']['llm_time']} 秒")
            print(f"   - 總時間：{result['stats']['total_time']} 秒")
            print(f"   - 來源數量：{result['stats']['num_sources']} 個")
            
    except Exception as e:
        print(f"\n❌ 發生錯誤：{str(e)}")
        print("\n💡 請確認：")
        print("   1. 是否已執行 ingest.py 建立索引？")
        print("   2. Ollama 服務是否正在運行？")
        print("   3. 模型是否已安裝？")

