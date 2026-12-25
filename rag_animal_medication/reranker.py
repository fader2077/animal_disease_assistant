"""
Reranker Module - BGE Reranker for Enhanced RAG Accuracy
此模組負責：
1. 載入 bge-reranker-base 模型
2. 對 FAISS 檢索結果進行重排序
3. 過濾低相關性文件，提升 LLM 答案品質
"""

from typing import List, Tuple
from langchain_core.documents import Document
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer


class BGEReranker:
    """BGE Reranker 模型封裝"""
    
    def __init__(self, model_name: str = "BAAI/bge-reranker-base"):
        """初始化 Reranker 模型
        
        Args:
            model_name: Hugging Face 模型名稱
        """
        print(f"🔄 載入 Reranker 模型：{model_name}...")
        
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name)
        self.model.eval()
        
        # 檢查是否有 GPU
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model.to(self.device)
        
        print(f"✅ Reranker 載入完成！(使用 {self.device})\n")
    
    def rerank(
        self, 
        query: str, 
        documents: List[Document], 
        top_k: int = 3
    ) -> List[Tuple[Document, float]]:
        """重排序文件並返回 Top-K 結果
        
        Args:
            query: 使用者查詢
            documents: FAISS 檢索到的文件列表
            top_k: 返回前 K 個最相關的文件
        
        Returns:
            [(Document, score), ...] 按相關性評分降序排列
        """
        
        if not documents:
            return []
        
        print(f"🔄 Reranker 正在評分 {len(documents)} 份文件...")
        
        # 準備輸入對：(query, document)
        pairs = [(query, doc.page_content) for doc in documents]
        
        # 批次編碼
        with torch.no_grad():
            inputs = self.tokenizer(
                pairs,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt"
            ).to(self.device)
            
            # 獲取相關性評分
            scores = self.model(**inputs).logits.squeeze(-1).cpu().numpy()
        
        # 將文件與評分配對
        doc_scores = list(zip(documents, scores))
        
        # 按評分降序排序
        doc_scores.sort(key=lambda x: x[1], reverse=True)
        
        # 返回 Top-K
        top_results = doc_scores[:top_k]
        
        print(f"✅ Reranker 完成！Top-{top_k} 評分範圍：{top_results[0][1]:.4f} ~ {top_results[-1][1]:.4f}\n")
        
        return top_results
    
    def rerank_with_threshold(
        self,
        query: str,
        documents: List[Document],
        top_k: int = 3,
        threshold: float = 0.0
    ) -> List[Tuple[Document, float]]:
        """重排序並過濾低於閾值的文件
        
        Args:
            query: 使用者查詢
            documents: FAISS 檢索到的文件列表
            top_k: 返回前 K 個最相關的文件
            threshold: 最低相關性閾值
        
        Returns:
            [(Document, score), ...] 過濾後的結果
        """
        
        # 先進行重排序
        ranked_docs = self.rerank(query, documents, top_k=len(documents))
        
        # 過濾低於閾值的文件
        filtered_docs = [(doc, score) for doc, score in ranked_docs if score >= threshold]
        
        # 取 Top-K
        return filtered_docs[:top_k]


# 全局 Reranker 實例（延遲載入）
_reranker_instance = None


def get_reranker(model_name: str = "BAAI/bge-reranker-base") -> BGEReranker:
    """獲取全局 Reranker 實例（單例模式）"""
    global _reranker_instance
    
    if _reranker_instance is None:
        _reranker_instance = BGEReranker(model_name)
    
    return _reranker_instance


def rerank_documents(
    query: str,
    documents: List[Document],
    top_k: int = 3,
    threshold: float = float("-inf")
) -> List[Document]:
    """便捷函數：重排序文件（僅返回 Document，不包含分數）
    
    Args:
        query: 使用者查詢
        documents: FAISS 檢索到的文件列表
        top_k: 返回前 K 個最相關的文件
        threshold: 最低相關性閾值（分數是未正規化的 logit，相關文件也可能為負，預設不過濾）
    
    Returns:
        重排序後的 Top-K 文件列表
    """
    
    reranker = get_reranker()
    ranked_results = reranker.rerank_with_threshold(query, documents, top_k, threshold)
    
    # 只返回 Document（不包含分數）
    return [doc for doc, score in ranked_results]


if __name__ == "__main__":
    """測試 Reranker 功能"""
    
    from langchain_core.documents import Document
    
    print("="*60)
    print("🧪 Reranker 模組測試")
    print("="*60 + "\n")
    
    # 創建測試文件
    test_docs = [
        Document(page_content="效美素-100 是一種用於治療豬呼吸道疾病的抗生素。", metadata={"source": "doc1"}),
        Document(page_content="今天天氣很好，適合出去散步。", metadata={"source": "doc2"}),
        Document(page_content="安止可乾粉注射劑含有 Ceftiofur Sodium 成分。", metadata={"source": "doc3"}),
        Document(page_content="Python 是一種流行的程式語言。", metadata={"source": "doc4"}),
        Document(page_content="呼吸道疾病可以使用多種抗生素治療。", metadata={"source": "doc5"})
    ]
    
    # 測試查詢
    test_query = "效美素-100 的用途是什麼？"
    
    print(f"📝 測試查詢：{test_query}\n")
    print(f"📚 候選文件數量：{len(test_docs)}\n")
    
    try:
        # 載入 Reranker
        reranker = get_reranker()
        
        # 重排序（Top-3）
        ranked_docs = reranker.rerank(test_query, test_docs, top_k=3)
        
        print("\n🏆 重排序結果（Top-3）：\n")
        for i, (doc, score) in enumerate(ranked_docs, 1):
            print(f"[{i}] 評分：{score:.4f}")
            print(f"    內容：{doc.page_content}")
            print(f"    來源：{doc.metadata.get('source', '未知')}\n")
        
        print("\n" + "="*60)
        print("✅ 測試完成！")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ 測試失敗：{str(e)}")
        print("\n💡 請確認：")
        print("   1. 是否已安裝 transformers 和 torch？")
        print("   2. 網路連接是否正常（首次需下載模型）？")
