"""
Knowledge Base Manager - Dynamic File Upload & FAISS Update
此模組負責：
1. 接收使用者上傳的文件（PDF, TXT, CSV）
2. 切割文件內容為 chunks
3. 將新的向量動態加入 FAISS 索引
4. 提供知識庫管理功能
"""

import os
import uuid
from typing import List, Dict, Optional
from datetime import datetime
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader,
    CSVLoader,
    UnstructuredFileLoader
)
from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings
from config import EMBEDDING_MODEL


# 設定路徑
FAISS_INDEX_PATH = "faiss_index"
UPLOAD_DIR = "uploaded_files"

# 確保上傳目錄存在
os.makedirs(UPLOAD_DIR, exist_ok=True)


class KnowledgeBaseManager:
    """知識庫管理器"""
    
    def __init__(self, faiss_index_path: str = FAISS_INDEX_PATH):
        """初始化知識庫管理器
        
        Args:
            faiss_index_path: FAISS 索引路徑
        """
        self.faiss_index_path = faiss_index_path
        self.embeddings = OllamaEmbeddings(model=EMBEDDING_MODEL)
        
        # 載入現有索引
        try:
            self.db = FAISS.load_local(
                faiss_index_path,
                self.embeddings,
                allow_dangerous_deserialization=True
            )
            print(f"✅ 載入現有 FAISS 索引：{faiss_index_path}")
        except Exception as e:
            print(f"⚠️ 無法載入現有索引：{str(e)}")
            self.db = None
    
    def load_document(self, file_path: str, file_type: str = None) -> List[Document]:
        """載入文件內容
        
        Args:
            file_path: 文件路徑
            file_type: 文件類型（pdf, txt, csv, auto）
        
        Returns:
            Document 列表
        """
        
        # 自動檢測文件類型
        if file_type is None:
            _, ext = os.path.splitext(file_path)
            file_type = ext.lower().replace('.', '')
        
        print(f"📄 載入文件：{file_path} (類型：{file_type})")
        
        try:
            # 根據文件類型選擇 Loader
            if file_type == 'pdf':
                loader = PyPDFLoader(file_path)
            elif file_type == 'txt':
                loader = TextLoader(file_path, encoding='utf-8')
            elif file_type == 'csv':
                loader = CSVLoader(file_path, encoding='utf-8')
            else:
                # 使用通用 Loader
                loader = UnstructuredFileLoader(file_path)
            
            documents = loader.load()
            print(f"   ✅ 成功載入 {len(documents)} 個文件區塊")
            return documents
        
        except Exception as e:
            print(f"   ❌ 載入失敗：{str(e)}")
            return []
    
    def split_documents(
        self,
        documents: List[Document],
        chunk_size: int = 500,
        chunk_overlap: int = 50
    ) -> List[Document]:
        """切割文件為 chunks
        
        Args:
            documents: 文件列表
            chunk_size: 每個 chunk 的大小
            chunk_overlap: chunk 之間的重疊
        
        Returns:
            切割後的 Document 列表
        """
        
        print(f"✂️ 切割文件：chunk_size={chunk_size}, overlap={chunk_overlap}")
        
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", "。", "！", "？", "，", " ", ""]
        )
        
        chunks = text_splitter.split_documents(documents)
        print(f"   ✅ 切割完成：{len(chunks)} 個 chunks")
        
        return chunks
    
    def add_documents_to_index(
        self,
        documents: List[Document],
        save_index: bool = True
    ) -> bool:
        """將文件加入 FAISS 索引
        
        Args:
            documents: 要加入的文件列表
            save_index: 是否立即儲存索引
        
        Returns:
            是否成功
        """
        
        if not documents:
            print("⚠️ 沒有文件可加入")
            return False
        
        print(f"➕ 將 {len(documents)} 個文件加入 FAISS 索引...")
        
        try:
            # 如果索引不存在，創建新索引
            if self.db is None:
                print("   📊 創建新的 FAISS 索引...")
                self.db = FAISS.from_documents(documents, self.embeddings)
            else:
                # 將文件加入現有索引
                self.db.add_documents(documents)
            
            # 儲存索引
            if save_index:
                self.db.save_local(self.faiss_index_path)
                print(f"   💾 索引已儲存至：{self.faiss_index_path}")
            
            print("   ✅ 文件加入成功！")
            return True
        
        except Exception as e:
            print(f"   ❌ 加入失敗：{str(e)}")
            return False
    
    def upload_and_process_file(
        self,
        file_content: bytes,
        filename: str,
        chunk_size: int = 500,
        chunk_overlap: int = 50
    ) -> Dict:
        """處理上傳的文件（完整流程）
        
        Args:
            file_content: 文件內容（bytes）
            filename: 文件名稱
            chunk_size: chunk 大小
            chunk_overlap: chunk 重疊
        
        Returns:
            處理結果字典
        """
        
        print("="*60)
        print(f"📤 處理上傳文件：{filename}")
        print("="*60)
        
        # 生成唯一文件名
        file_id = str(uuid.uuid4())
        _, ext = os.path.splitext(filename)
        saved_filename = f"{file_id}{ext}"
        file_path = os.path.join(UPLOAD_DIR, saved_filename)
        
        # 儲存文件
        with open(file_path, 'wb') as f:
            f.write(file_content)
        print(f"💾 文件已儲存：{file_path}")
        
        # 載入文件
        documents = self.load_document(file_path)
        
        if not documents:
            return {
                "success": False,
                "message": "文件載入失敗",
                "file_id": file_id,
                "chunks": 0
            }
        
        # 切割文件
        chunks = self.split_documents(documents, chunk_size, chunk_overlap)
        
        # 添加 metadata
        for chunk in chunks:
            chunk.metadata.update({
                "file_id": file_id,
                "original_filename": filename,
                "upload_time": datetime.utcnow().isoformat()
            })
        
        # 加入索引
        success = self.add_documents_to_index(chunks, save_index=True)
        
        if success:
            return {
                "success": True,
                "message": "文件處理完成",
                "file_id": file_id,
                "filename": filename,
                "chunks": len(chunks),
                "saved_path": file_path
            }
        else:
            return {
                "success": False,
                "message": "文件加入索引失敗",
                "file_id": file_id,
                "chunks": len(chunks)
            }
    
    def get_index_stats(self) -> Dict:
        """獲取索引統計資訊
        
        Returns:
            統計資訊字典
        """
        
        if self.db is None:
            return {
                "total_documents": 0,
                "index_exists": False
            }
        
        return {
            "total_documents": self.db.index.ntotal,
            "index_exists": True,
            "index_path": self.faiss_index_path
        }


# 全局管理器實例
_manager_instance = None


def get_knowledge_manager() -> KnowledgeBaseManager:
    """獲取全局知識庫管理器實例（單例模式）"""
    global _manager_instance
    
    if _manager_instance is None:
        _manager_instance = KnowledgeBaseManager()
    
    return _manager_instance


if __name__ == "__main__":
    """測試知識庫管理器"""
    
    print("="*60)
    print("🧪 知識庫管理器測試")
    print("="*60 + "\n")
    
    try:
        # 創建管理器
        manager = KnowledgeBaseManager()
        
        # 獲取索引統計
        stats = manager.get_index_stats()
        print(f"📊 當前索引統計：")
        print(f"   - 文件總數：{stats['total_documents']}")
        print(f"   - 索引存在：{stats['index_exists']}")
        
        # 測試文件上傳（模擬）
        test_content = b"This is a test document for knowledge base management."
        test_filename = "test_document.txt"
        
        print(f"\n📝 測試上傳：{test_filename}")
        result = manager.upload_and_process_file(
            test_content,
            test_filename,
            chunk_size=50,
            chunk_overlap=10
        )
        
        print(f"\n📈 處理結果：")
        print(f"   - 成功：{result['success']}")
        print(f"   - 訊息：{result['message']}")
        print(f"   - Chunks：{result['chunks']}")
        
        # 更新統計
        stats = manager.get_index_stats()
        print(f"\n📊 更新後統計：")
        print(f"   - 文件總數：{stats['total_documents']}")
        
    except Exception as e:
        print(f"\n❌ 測試失敗：{str(e)}")
