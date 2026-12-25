"""
FastAPI Backend V5 - Multilingual Multimodal RAG System
Features:
- [V3] Streaming response & Database persistence
- [V4] Reranker for enhanced accuracy
- [V4] Agent + Multi-Tool support (RAG, Web Search, Calculator)
- [V4] Dynamic knowledge base management (File Upload)
- [V5] Multilingual STT (Whisper) - Speech input in Indonesian/Vietnamese/Filipino
- [V5] Multilingual TTS (Edge-TTS + XTTS-v2 Voice Cloning)
- [V5] Anti-detection cross-modal transform
"""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Depends, UploadFile, File, Form
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
import asyncio
import json
import sys
import os
import uuid
import tempfile
import glob

# Add parent directory to path
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)
os.chdir(parent_dir)

from chain import load_rag_chain, query_with_stats, get_available_models, PROMPT_TEMPLATE, anti_detect_transform
from agent_tools import create_animal_drug_agent, query_agent
from knowledge_manager import get_knowledge_manager
from config import *

# [V5] Multimodal modules - lazy loaded
whisper_service = None
tts_service = None

# ============================================================================
# Database Setup
# ============================================================================

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./chat_history.db")
engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Database Models
class ChatSession(Base):
    """Chat session model"""
    __tablename__ = "chat_sessions"
    
    id = Column(String, primary_key=True, index=True)
    title = Column(String, default="新對話")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")

class ChatMessage(Base):
    """Chat message model"""
    __tablename__ = "chat_messages"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    session_id = Column(String, ForeignKey("chat_sessions.id"), nullable=False)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    sources = Column(JSON, nullable=True)
    contexts = Column(JSON, nullable=True)
    stats = Column(JSON, nullable=True)
    full_prompt = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    session = relationship("ChatSession", back_populates="messages")

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ============================================================================
# Pydantic Models
# ============================================================================

class MessageCreate(BaseModel):
    """Create new message"""
    content: str = Field(..., min_length=1)
    stream: bool = Field(False, description="Enable streaming")
    enable_reranker: bool = Field(False, description="[V4] Enable Reranker")
    use_agent: bool = Field(False, description="[V4] Use Agent mode")
    return_full_prompt: bool = Field(False)
    # Dynamic parameters (if not provided, use current_config)
    model: Optional[str] = Field(None, description="Override LLM model")
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0, description="Override temperature")
    top_k: Optional[int] = Field(None, ge=1, le=20, description="Override retrieval top K")

class QueryRequest(BaseModel):
    """Query request"""
    question: str = Field(..., min_length=1)
    enable_reranker: bool = Field(False, description="[V4] Enable Reranker")
    use_agent: bool = Field(False, description="[V4] Use Agent mode")
    return_full_prompt: bool = Field(False)
    # Dynamic parameters
    model: Optional[str] = Field(None, description="Override LLM model")
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0, description="Override temperature")
    top_k: Optional[int] = Field(None, ge=1, le=20, description="Override retrieval top K")
    # Session persistence
    session_id: Optional[str] = Field(None, description="Chat session ID for message persistence")

class KnowledgeUploadResponse(BaseModel):
    """Upload response"""
    success: bool
    message: str
    file_id: Optional[str] = None
    filename: Optional[str] = None
    chunks: int = 0

class KnowledgeStatsResponse(BaseModel):
    """Knowledge base stats"""
    total_documents: int
    index_exists: bool

class ConfigUpdate(BaseModel):
    """Configuration update model"""
    model: Optional[str] = Field(None, description="LLM model name")
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0, description="LLM temperature")
    top_k: Optional[int] = Field(None, ge=1, le=20, description="Retrieval top K")
    rerank_top_k: Optional[int] = Field(None, ge=1, le=10, description="Rerank top K")
    prompt_template: Optional[str] = Field(None, description="RAG system prompt template")
    agent_prompt: Optional[str] = Field(None, description="Agent system prompt")
    enable_reranker: Optional[bool] = Field(None, description="Enable reranker by default")
    enable_web_search: Optional[bool] = Field(None, description="Enable web search tool")
    enable_calculator: Optional[bool] = Field(None, description="Enable calculator tool")

# ============================================================================
# Global State
# ============================================================================

rag_chain = None
agent_executor = None
knowledge_manager = None
current_config = {
    "model": LLM_MODEL,
    "temperature": LLM_TEMPERATURE,
    "top_k": RETRIEVAL_K,
    "prompt_template": PROMPT_TEMPLATE,
    "agent_prompt": "你是一個專業的動物藥物與寵物健康顧問助理。你可以使用多種工具來回答問題：\n1. animal_drug_knowledge - 查詢動物藥物知識庫\n2. duckduckgo_search - 搜尋最新資訊\n3. calculator - 進行數學計算\n\n請根據問題選擇合適的工具，並提供清晰、專業的回答。",
    "enable_reranker": False,
    "rerank_top_k": 3,
    "enable_web_search": True,
    "enable_calculator": True
}

# ============================================================================
# Initialization
# ============================================================================

async def initialize_rag_chain():
    """Initialize RAG chain"""
    global rag_chain
    try:
        loop = asyncio.get_event_loop()
        rag_chain = await loop.run_in_executor(
            None,
            load_rag_chain,
            current_config["model"],
            current_config["temperature"],
            current_config["top_k"],
            current_config["prompt_template"]
        )
        return True
    except Exception as e:
        print(f"❌ RAG chain initialization failed: {e}")
        return False

async def initialize_agent():
    """Initialize Agent system"""
    global agent_executor, rag_chain
    
    if rag_chain is None:
        print("⚠️ Agent 需要先初始化 RAG chain")
        return False
    
    try:
        loop = asyncio.get_event_loop()
        agent_executor = await loop.run_in_executor(
            None,
            create_animal_drug_agent,
            rag_chain,
            AGENT_MODEL,
            current_config["temperature"],
            current_config["enable_web_search"],
            current_config["enable_calculator"],
            current_config["agent_prompt"]
        )
        return True
    except Exception as e:
        print(f"❌ Agent initialization failed: {e}")
        return False

async def initialize_knowledge_manager():
    """Initialize Knowledge Base Manager"""
    global knowledge_manager
    
    try:
        loop = asyncio.get_event_loop()
        knowledge_manager = await loop.run_in_executor(None, get_knowledge_manager)
        return True
    except Exception as e:
        print(f"❌ Knowledge Manager initialization failed: {e}")
        return False

# ============================================================================
# Streaming Helper
# ============================================================================

async def stream_rag_response(
    question: str,
    enable_reranker: bool = False,
    return_full_prompt: bool = False,
    session_id: Optional[str] = None
) -> AsyncGenerator[str, None]:
    """Stream RAG response, saving it to the session when one is given"""
    if rag_chain is None:
        yield json.dumps({"type": "error", "content": "RAG system not initialized"}) + "\n"
        return
    
    def answer_and_save():
        """Runs in a worker thread, so the answer is saved even when the client leaves while it is generated"""
        result = query_with_stats(
            rag_chain, question, return_full_prompt, enable_reranker, current_config["rerank_top_k"]
        )
        sources = [{"content": doc.page_content, "file": doc.metadata.get('source', 'Unknown')} 
                   for doc in result['source_documents']]
        contexts = [doc.page_content for doc in result['source_documents']]
        
        if session_id:
            with SessionLocal() as db:
                db.add(ChatMessage(
                    session_id=session_id,
                    role="assistant",
                    content=result['answer'],
                    sources=sources,
                    contexts=contexts,
                    stats=result['stats'],
                    full_prompt=result.get('full_prompt')
                ))
                db.commit()
        return result, sources, contexts
    
    try:
        loop = asyncio.get_event_loop()
        result, sources, contexts = await loop.run_in_executor(None, answer_and_save)
        words = result['answer'].split(' ')
        
        for i, word in enumerate(words):
            chunk = {"type": "content", "content": word + (' ' if i < len(words) - 1 else '')}
            yield json.dumps(chunk, ensure_ascii=False) + "\n"
            await asyncio.sleep(0.05)
        
        metadata = {
            "type": "metadata",
            "sources": sources,
            "contexts": contexts,
            "stats": result['stats'],
            "full_prompt": result.get('full_prompt')
        }
        yield json.dumps(metadata, ensure_ascii=False) + "\n"
        yield json.dumps({"type": "done"}) + "\n"
    
    except Exception as e:
        yield json.dumps({"type": "error", "content": str(e)}) + "\n"

# ============================================================================
# FastAPI App
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler"""
    global whisper_service, tts_service

    print("🚀 Starting Multilingual Multimodal RAG System API V5...")
    print("📊 Initializing database...")
    print("✅ Database initialized")
    
    print("🔄 Initializing RAG chain...")
    if await initialize_rag_chain():
        print("✅ RAG chain initialized successfully")
    else:
        print("⚠️ RAG chain initialization failed")
    
    print("🤖 Initializing Agent system...")
    if await initialize_agent():
        print("✅ Agent initialized successfully")
    else:
        print("⚠️ Agent initialization failed")
    
    print("📚 Initializing Knowledge Base Manager...")
    if await initialize_knowledge_manager():
        print("✅ Knowledge Manager initialized")
    else:
        print("⚠️ Knowledge Manager initialization failed")

    # [V5] Lazy import multimodal modules
    print("🎤 Preparing STT module (lazy load on first use)...")
    try:
        from modules.stt import whisper_service as ws
        whisper_service = ws
        print("✅ STT module ready")
    except Exception as e:
        print(f"⚠️ STT module import failed: {e}")

    print("🔊 Preparing TTS module (lazy load on first use)...")
    try:
        from modules.tts import tts_service as ts
        tts_service = ts
        print("✅ TTS module ready")
    except Exception as e:
        print(f"⚠️ TTS module import failed: {e}")

    # Ensure media directories exist
    os.makedirs("generated_media", exist_ok=True)
    os.makedirs("voice_samples", exist_ok=True)
    
    print("\n" + "="*60)
    print("🎯 V5 Features:")
    print("  - [V3] Streaming + Database")
    print("  - [V4] Reranker (BGE-Reranker-Base)")
    print("  - [V4] Agent (RAG + Web Search + Calculator)")
    print("  - [V4] Dynamic Knowledge Upload")
    print("  - [V5] 🎤 Multilingual STT (Whisper large-v3)")
    print("  - [V5] 🔊 Multilingual TTS (Edge-TTS + XTTS-v2)")
    print("  - [V5] 🌏 Languages: 印尼語/越南語/菲律賓語/中文/English")
    print("="*60 + "\n")
    print(f"✨ Server ready at http://localhost:8002")
    
    yield  # Application runs here
    
    # Cleanup on shutdown
    print("\n🛑 Shutting down server...")
    # Clean up old generated media (older than 1 hour)
    _cleanup_old_media()
    print("✅ Cleanup completed")

app = FastAPI(
    title="動物用藥專家系統 API V5 - 多語系多模態",
    description="Multilingual Multimodal RAG System: STT (Whisper) + RAG + TTS (Edge-TTS/XTTS-v2)",
    version="5.0.0",
    lifespan=lifespan
)

# No CORS headers: the API has no login, so other websites must not be able to read it.
# The page is served from here instead of being opened as a file.
@app.get("/app", include_in_schema=False)
async def frontend():
    return FileResponse("frontend/index_v4.html")

# ============================================================================
# [V4] Knowledge Base Management Endpoints
# ============================================================================

@app.post("/api/knowledge/upload", response_model=KnowledgeUploadResponse)
async def upload_knowledge_file(
    file: UploadFile = File(...),
    chunk_size: int = Form(500),
    chunk_overlap: int = Form(50)
):
    """[V4] Upload file to knowledge base"""
    
    if knowledge_manager is None:
        raise HTTPException(status_code=500, detail="Knowledge Manager not initialized")
    
    # 檢查文件類型
    allowed_extensions = ['.pdf', '.txt', '.csv']
    file_ext = os.path.splitext(file.filename)[1].lower()
    
    if file_ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"不支援的文件類型：{file_ext}。支援：{', '.join(allowed_extensions)}"
        )
    
    try:
        # 讀取文件內容
        content = await file.read()
        
        # 處理文件
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            knowledge_manager.upload_and_process_file,
            content,
            file.filename,
            chunk_size,
            chunk_overlap
        )
        
        # 如果成功，重新載入 RAG chain 和 Agent
        if result['success']:
            await initialize_rag_chain()
            await initialize_agent()
        
        return KnowledgeUploadResponse(**result)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/knowledge/stats", response_model=KnowledgeStatsResponse)
async def get_knowledge_stats():
    """[V4] Get knowledge base statistics"""
    
    if knowledge_manager is None:
        raise HTTPException(status_code=500, detail="Knowledge Manager not initialized")
    
    loop = asyncio.get_event_loop()
    stats = await loop.run_in_executor(None, knowledge_manager.get_index_stats)
    
    return KnowledgeStatsResponse(**stats)

# ============================================================================
# [V4] Agent Query Endpoint
# ============================================================================

@app.post("/api/agent/query")
async def agent_query(request: QueryRequest, db: Session = Depends(get_db)):
    """[V4] Query using Agent (multi-tool) with optional session persistence"""
    
    print(f"\n{'='*60}")
    print(f"🤖 Agent 查詢請求接收")
    print(f"  問題: {request.question[:50]}...")
    print(f"  模型: {request.model or current_config['model']}")
    print(f"  溫度: {request.temperature or current_config['temperature']}")
    if request.session_id:
        print(f"  會話: {request.session_id}")
    print(f"{'='*60}")
    
    if agent_executor is None:
        print("❌ Agent 執行器尚未初始化")
        raise HTTPException(status_code=500, detail="Agent not initialized")
    
    try:
        print("⏳ 執行 Agent 查詢...")
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            query_agent,
            agent_executor,
            request.question
        )
        
        print(f"✅ Agent 查詢完成")
        print(f"  成功: {result['success']}")
        print(f"  回答長度: {len(result.get('answer', ''))}")
        print(f"  總時間: {result.get('stats', {}).get('total_time', 0)}s")
        print(f"  工具使用數: {result.get('stats', {}).get('tools_used', 0)}")
        print(f"  參考來源數: {len(result.get('sources', []))}")
        
        # 如果提供了會話 ID，保存消息到數據庫
        if request.session_id:
            # 保存用戶消息
            user_msg = ChatMessage(
                session_id=request.session_id,
                role="user",
                content=request.question
            )
            db.add(user_msg)
            
            # 保存 Assistant 回應
            intermediate_steps_data = [
                {"tool": step[0].tool, "input": step[0].tool_input, "output": str(step[1])[:200]}
                for step in result.get('intermediate_steps', [])
                if len(step) >= 2 and hasattr(step[0], 'tool')
            ]
            
            assistant_msg = ChatMessage(
                session_id=request.session_id,
                role="assistant",
                content=result['answer'],
                sources=result.get('sources', []),
                stats={
                    **result.get('stats', {}),
                    "intermediate_steps": intermediate_steps_data
                }
            )
            db.add(assistant_msg)
            
            # 更新會話時間戳
            session = db.query(ChatSession).filter(ChatSession.id == request.session_id).first()
            if session:
                session.updated_at = datetime.utcnow()
            
            db.commit()
            print(f"   ✅ 消息已保存到會話 {request.session_id}")
        
        print()
        
        # 構建中間步驟信息
        intermediate_steps_info = [
            {
                "tool": step[0].tool if hasattr(step[0], 'tool') else "unknown",
                "input": step[0].tool_input if hasattr(step[0], 'tool_input') else "",
                "output": str(step[1])[:200] + ("..." if len(str(step[1])) > 200 else "")
            }
            for step in result.get('intermediate_steps', [])
            if len(step) >= 2
        ]
        
        # 確保 stats 包含所有必要欄位
        stats = result.get('stats', {})
        stats['intermediate_steps'] = intermediate_steps_info
        
        return {
            "answer": result['answer'],
            "success": result['success'],
            "intermediate_steps": intermediate_steps_info,
            "sources": result.get('sources', []),
            "stats": stats
        }
    
    except Exception as e:
        print(f"❌ Agent 查詢失敗: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================================
# Chat Session Endpoints (從 V3 繼承)
# ============================================================================

@app.post("/api/chats")
async def create_chat_session(
    session_data: dict = {"title": "新對話"},
    db: Session = Depends(get_db)
):
    """Create new chat session"""
    session_id = str(uuid.uuid4())
    new_session = ChatSession(
        id=session_id,
        title=session_data.get("title", "新對話")
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    
    return {
        "id": new_session.id,
        "title": new_session.title,
        "created_at": new_session.created_at,
        "updated_at": new_session.updated_at,
        "message_count": 0
    }

@app.get("/api/chats")
async def get_chat_sessions(db: Session = Depends(get_db)):
    """Get all chat sessions"""
    sessions = db.query(ChatSession).order_by(ChatSession.updated_at.desc()).all()
    
    return [{
        "id": s.id,
        "title": s.title,
        "created_at": s.created_at,
        "updated_at": s.updated_at,
        "message_count": len(s.messages)
    } for s in sessions]

@app.get("/api/chats/{session_id}")
async def get_chat_session(session_id: str, db: Session = Depends(get_db)):
    """Get specific chat session"""
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
        "message_count": len(session.messages)
    }

@app.delete("/api/chats/{session_id}")
async def delete_chat_session(session_id: str, db: Session = Depends(get_db)):
    """Delete chat session"""
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    db.delete(session)
    db.commit()
    
    return {"message": "Session deleted successfully"}

class RenameRequest(BaseModel):
    """Rename request model"""
    title: str = Field(..., min_length=1, description="New title for the chat session")

@app.put("/api/chats/{session_id}/rename")
async def rename_chat_session(session_id: str, request: RenameRequest, db: Session = Depends(get_db)):
    """Rename chat session"""
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session.title = request.title
    session.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(session)
    
    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at,
        "updated_at": session.updated_at
    }

@app.delete("/api/chats/{session_id}/messages")
async def clear_chat_messages(session_id: str, db: Session = Depends(get_db)):
    """Clear all messages in a chat session"""
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Delete all messages
    db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
    session.updated_at = datetime.utcnow()
    db.commit()
    
    return {"message": "Messages cleared successfully"}

@app.get("/api/chats/{session_id}/messages")
async def get_session_messages(session_id: str, db: Session = Depends(get_db)):
    """Get messages for a session"""
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    messages = db.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at).all()
    
    return [{
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "sources": m.sources,
        "contexts": m.contexts,
        "stats": m.stats,
        "created_at": m.created_at
    } for m in messages]

@app.post("/api/chats/{session_id}/messages")
async def send_message(
    session_id: str,
    message: MessageCreate,
    db: Session = Depends(get_db)
):
    """Send message to chat session"""
    session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Save user message
    user_msg = ChatMessage(
        session_id=session_id,
        role="user",
        content=message.content
    )
    db.add(user_msg)
    db.commit()
    
    # Handle streaming
    if message.stream:
        return StreamingResponse(
            stream_rag_response(message.content, message.enable_reranker, message.return_full_prompt, session_id),
            media_type="application/x-ndjson"
        )
    
    # Non-streaming response
    if rag_chain is None:
        raise HTTPException(status_code=500, detail="RAG system not initialized")
    
    try:
        result = query_with_stats(
            rag_chain,
            message.content,
            message.return_full_prompt,
            message.enable_reranker,
            current_config["rerank_top_k"]
        )
        
        # Save assistant message
        sources = [{"content": doc.page_content, "file": doc.metadata.get('source', 'Unknown')} 
                   for doc in result['source_documents']]
        contexts = [doc.page_content for doc in result['source_documents']]
        
        assistant_msg = ChatMessage(
            session_id=session_id,
            role="assistant",
            content=result['answer'],
            sources=sources,
            contexts=contexts,
            stats=result['stats'],
            full_prompt=result.get('full_prompt')
        )
        db.add(assistant_msg)
        session.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(assistant_msg)
        
        return {
            "id": assistant_msg.id,
            "role": "assistant",
            "content": assistant_msg.content,
            "sources": assistant_msg.sources,
            "contexts": assistant_msg.contexts,
            "stats": assistant_msg.stats,
            "full_prompt": assistant_msg.full_prompt,
            "created_at": assistant_msg.created_at
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================================
# [V5] Multilingual Speech-to-Text Endpoints
# ============================================================================

@app.post("/api/speech/transcribe")
async def speech_transcribe(
    audio: UploadFile = File(...),
    source_lang: Optional[str] = Form(None),
):
    """
    [V5] 上傳音訊進行多語系語音辨識（STT）。
    支援印尼語、越南語、菲律賓語、中文、英文等。

    - audio: 音訊檔案（wav/mp3/m4a/webm）
    - source_lang: 來源語言代碼（可選，None=自動偵測）
    """
    if whisper_service is None:
        raise HTTPException(status_code=503, detail="STT 模組未載入")

    content = await audio.read()
    suffix = os.path.splitext(audio.filename or ".wav")[1]
    tmp_path = whisper_service.save_upload_to_temp(content, suffix=suffix)

    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, whisper_service.transcribe, tmp_path, source_lang
        )
        return {
            "success": True,
            "text": result["text"],
            "language": result["language"],
            "language_probability": result["language_probability"],
            "duration": result["duration"],
            "segments": result["segments"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"語音辨識失敗: {str(e)}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.post("/api/speech/query")
async def speech_query(
    audio: UploadFile = File(...),
    target_lang: str = Form("zh"),
    tts_engine: str = Form("edge-tts"),
    voice_id: Optional[str] = Form(None),
    use_agent: bool = Form(False),
    enable_reranker: bool = Form(False),
):
    """
    [V5] 一站式語音查詢：語音輸入 → 轉錄 → RAG 查詢 → TTS 語音回覆。

    - audio: 移工的語音錄音
    - target_lang: 回覆語言（id/vi/tl/zh/en）
    - tts_engine: TTS 引擎（edge-tts / xtts-v2）
    - voice_id: XTTS-v2 語音樣本 ID（可選）
    - use_agent: 是否使用 Agent 模式
    """
    import time as _time
    pipeline_start = _time.time()

    if whisper_service is None:
        raise HTTPException(status_code=503, detail="STT 模組未載入")
    if tts_service is None:
        raise HTTPException(status_code=503, detail="TTS 模組未載入")

    # Step 1: Save uploaded audio
    content = await audio.read()
    suffix = os.path.splitext(audio.filename or ".wav")[1]
    tmp_path = whisper_service.save_upload_to_temp(content, suffix=suffix)

    try:
        # Step 2: Whisper STT
        stt_start = _time.time()
        loop = asyncio.get_event_loop()
        stt_result = await loop.run_in_executor(
            None, whisper_service.transcribe, tmp_path, None
        )
        stt_time = _time.time() - stt_start

        question_text = stt_result["text"]
        detected_lang = stt_result["language"]

        if not question_text.strip():
            return {
                "success": False,
                "error": "無法辨識語音內容，請重新錄製",
                "detected_lang": detected_lang,
            }

        # Step 3: RAG Query
        rag_start = _time.time()

        if use_agent and agent_executor is not None:
            rag_result = await loop.run_in_executor(
                None, query_agent, agent_executor, question_text
            )
            answer_text = rag_result["answer"]
            sources = rag_result.get("sources", [])
            rag_stats = rag_result.get("stats", {})
        elif rag_chain is not None:
            rag_result = await loop.run_in_executor(
                None,
                query_with_stats,
                rag_chain,
                question_text,
                False,
                enable_reranker,
                current_config["rerank_top_k"],
            )
            answer_text = rag_result["answer"]
            sources = [
                {"content": d.page_content, "file": d.metadata.get("source", "Unknown")}
                for d in rag_result["source_documents"]
            ]
            rag_stats = rag_result["stats"]
        else:
            raise HTTPException(status_code=503, detail="RAG 系統未初始化")

        rag_time = _time.time() - rag_start

        # Step 4: TTS — generate reply audio in target language
        tts_start = _time.time()
        # If target_lang != zh, we need to translate the answer first
        tts_text = answer_text

        reference_audio = None
        if tts_engine == "xtts-v2" and voice_id:
            reference_audio = os.path.join("voice_samples", os.path.basename(voice_id))
            if not os.path.exists(reference_audio):
                reference_audio = None
                tts_engine = "edge-tts"  # fallback

        audio_output_path = await tts_service.synthesize(
            text=tts_text,
            lang=target_lang,
            engine=tts_engine,
            reference_audio=reference_audio,
        )
        tts_time = _time.time() - tts_start

        total_time = _time.time() - pipeline_start

        # Build audio URL
        audio_filename = os.path.basename(audio_output_path)

        return {
            "success": True,
            "transcription": {
                "text": question_text,
                "language": detected_lang,
                "language_probability": stt_result["language_probability"],
            },
            "answer": {
                "text": answer_text,
                "audio_url": f"/api/media/{audio_filename}",
                "target_lang": target_lang,
                "tts_engine": tts_engine,
            },
            "sources": sources,
            "stats": {
                "stt_time": round(stt_time, 3),
                "rag_time": round(rag_time, 3),
                "tts_time": round(tts_time, 3),
                "total_time": round(total_time, 3),
                **rag_stats,
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"語音查詢管線失敗: {str(e)}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# ============================================================================
# [V5] Text-to-Speech Endpoints
# ============================================================================

@app.post("/api/tts/synthesize")
async def tts_synthesize(
    text: str = Form(...),
    lang: str = Form("zh"),
    engine: str = Form("edge-tts"),
    voice_id: Optional[str] = Form(None),
):
    """
    [V5] 文字轉語音合成。

    - text: 要合成的文字
    - lang: 目標語言代碼
    - engine: "edge-tts" 或 "xtts-v2"
    - voice_id: XTTS-v2 的語音樣本檔名
    """
    if tts_service is None:
        raise HTTPException(status_code=503, detail="TTS 模組未載入")

    reference_audio = None
    if engine == "xtts-v2" and voice_id:
        reference_audio = os.path.join("voice_samples", os.path.basename(voice_id))
        if not os.path.exists(reference_audio):
            raise HTTPException(status_code=404, detail=f"語音樣本不存在: {voice_id}")

    try:
        output_path = await tts_service.synthesize(
            text=text, lang=lang, engine=engine, reference_audio=reference_audio
        )
        audio_filename = os.path.basename(output_path)
        return {
            "success": True,
            "audio_url": f"/api/media/{audio_filename}",
            "lang": lang,
            "engine": engine,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS 合成失敗: {str(e)}")


@app.get("/api/tts/languages")
async def tts_languages():
    """[V5] 取得支援的語言及語音列表"""
    if tts_service is None:
        raise HTTPException(status_code=503, detail="TTS 模組未載入")

    return {
        "languages": tts_service.get_supported_languages(),
        "voices": tts_service.get_available_voices(),
    }


# ============================================================================
# [V5] Voice Sample Management (for XTTS-v2 cloning)
# ============================================================================

@app.post("/api/voice/upload")
async def upload_voice_sample(
    file: UploadFile = File(...),
    name: Optional[str] = Form(None),
):
    """
    [V5] 上傳農場主語音樣本（用於 XTTS-v2 語音克隆）。
    建議長度 5-10 秒，格式 WAV。
    """
    allowed_ext = {".wav", ".mp3", ".m4a", ".flac"}
    ext = os.path.splitext(file.filename or ".wav")[1].lower()
    if ext not in allowed_ext:
        raise HTTPException(status_code=400, detail=f"不支援的格式: {ext}")

    os.makedirs("voice_samples", exist_ok=True)
    # Keep only the base name, and force the checked extension
    stem = os.path.basename((name or "").replace("\\", "/")).lstrip(".")
    if os.path.splitext(stem)[1].lower() in allowed_ext:
        stem = os.path.splitext(stem)[0]
    filename = f"{stem or 'voice_' + uuid.uuid4().hex[:8]}{ext}"
    if os.path.exists(os.path.join("voice_samples", filename)):
        filename = f"{stem}_{uuid.uuid4().hex[:8]}{ext}"
    save_path = os.path.join("voice_samples", filename)

    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    return {
        "success": True,
        "voice_id": filename,
        "size_bytes": len(content),
        "message": f"語音樣本已儲存: {filename}",
    }


@app.get("/api/voice/list")
async def list_voice_samples():
    """[V5] 列出所有已上傳的語音樣本"""
    samples = []
    voice_dir = "voice_samples"
    if os.path.exists(voice_dir):
        for f in os.listdir(voice_dir):
            if f.startswith("."):
                continue
            fpath = os.path.join(voice_dir, f)
            if os.path.isfile(fpath):
                samples.append({
                    "voice_id": f,
                    "size_bytes": os.path.getsize(fpath),
                })
    return {"samples": samples}


@app.delete("/api/voice/{voice_id}")
async def delete_voice_sample(voice_id: str):
    """[V5] 刪除語音樣本"""
    # Sanitize: prevent path traversal
    safe_name = os.path.basename(voice_id)
    fpath = os.path.join("voice_samples", safe_name)
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="語音樣本不存在")
    os.remove(fpath)
    return {"success": True, "message": f"已刪除: {safe_name}"}


# ============================================================================
# [V5] Media File Serving
# ============================================================================

@app.get("/api/media/{filename}")
async def serve_media(filename: str):
    """[V5] 提供生成的音訊/影片檔案下載"""
    safe_name = os.path.basename(filename)
    fpath = os.path.join("generated_media", safe_name)
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="檔案不存在")

    ext = os.path.splitext(safe_name)[1].lower()
    media_types = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".mp4": "video/mp4",
        ".webm": "audio/webm",
        ".ogg": "audio/ogg",
    }
    return FileResponse(fpath, media_type=media_types.get(ext, "application/octet-stream"))


# ============================================================================
# [V5] Anti-Detection Endpoint
# ============================================================================

@app.post("/api/anti-detect")
async def anti_detect(
    text: str = Form(...),
    lang: str = Form("zh"),
):
    """
    [V5] 跨模態反轉錄防偵測：text → TTS → Whisper → 自然化文字。
    用於將 AI 生成文字轉化為更接近人類口述的文字。
    """
    try:
        result = await anti_detect_transform(text, lang=lang)
        return {
            "success": True,
            "original": text,
            "transformed": result,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"反轉錄轉換失敗: {str(e)}")


def _cleanup_old_media(max_age_hours: int = 1):
    """清理超過指定時間的生成媒體檔案"""
    import time as _time
    media_dir = "generated_media"
    if not os.path.exists(media_dir):
        return
    now = _time.time()
    for f in os.listdir(media_dir):
        if f.startswith("."):
            continue
        fpath = os.path.join(media_dir, f)
        if os.path.isfile(fpath) and (now - os.path.getmtime(fpath)) > max_age_hours * 3600:
            try:
                os.remove(fpath)
            except OSError:
                pass


# ============================================================================
# Legacy Endpoints
# ============================================================================

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "🐾 動物用藥專家系統 API V5 - 多語系多模態",
        "version": "5.0.0",
        "features": [
            "Streaming Response",
            "Database Persistence",
            "Reranker (BGE-Reranker-Base)",
            "Agent (RAG + Web Search + Calculator)",
            "Dynamic Knowledge Upload",
            "[V5] Multilingual STT (Whisper large-v3)",
            "[V5] Multilingual TTS (Edge-TTS + XTTS-v2)",
            "[V5] Voice Cloning",
            "[V5] Anti-Detection Transform",
        ],
        "endpoints": {
            "docs": "/docs",
            "knowledge_upload": "/api/knowledge/upload",
            "knowledge_stats": "/api/knowledge/stats",
            "agent_query": "/api/agent/query",
            "chat_sessions": "/api/chats",
            "query": "/api/query",
            "speech_transcribe": "/api/speech/transcribe",
            "speech_query": "/api/speech/query",
            "tts_synthesize": "/api/tts/synthesize",
            "tts_languages": "/api/tts/languages",
            "voice_upload": "/api/voice/upload",
            "voice_list": "/api/voice/list",
            "media": "/api/media/{filename}",
            "anti_detect": "/api/anti-detect",
        }
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "rag_chain_loaded": rag_chain is not None,
        "agent_loaded": agent_executor is not None,
        "knowledge_manager_loaded": knowledge_manager is not None,
        "stt_loaded": whisper_service is not None,
        "tts_loaded": tts_service is not None,
    }

@app.get("/api/config")
async def get_config():
    """Get current configuration"""
    return {
        "success": True,
        "config": current_config
    }

@app.post("/api/config")
async def update_config(config: ConfigUpdate):
    """Update configuration
    
    Updates the system configuration and reinitializes RAG chain and Agent if needed.
    
    Args:
        config: Configuration update request
        
    Returns:
        Updated configuration
        
    Raises:
        HTTPException: If reinitialization fails
    """
    global current_config
    
    # Track if we need to reinitialize components
    need_rag_reinit = False
    need_agent_reinit = False
    
    # Update config with provided values
    if config.model is not None and config.model != current_config.get("model"):
        current_config["model"] = config.model
        need_rag_reinit = True
        need_agent_reinit = True
        
    if config.temperature is not None and config.temperature != current_config.get("temperature"):
        current_config["temperature"] = config.temperature
        need_rag_reinit = True
        need_agent_reinit = True
        
    if config.top_k is not None and config.top_k != current_config.get("top_k"):
        current_config["top_k"] = config.top_k
        need_rag_reinit = True
        
    if config.rerank_top_k is not None:
        current_config["rerank_top_k"] = config.rerank_top_k
        
    if config.prompt_template is not None and config.prompt_template != current_config.get("prompt_template"):
        current_config["prompt_template"] = config.prompt_template
        need_rag_reinit = True
        
    if config.agent_prompt is not None:
        current_config["agent_prompt"] = config.agent_prompt
        need_agent_reinit = True
        
    if config.enable_reranker is not None:
        current_config["enable_reranker"] = config.enable_reranker
        
    if config.enable_web_search is not None:
        current_config["enable_web_search"] = config.enable_web_search
        need_agent_reinit = True
        
    if config.enable_calculator is not None:
        current_config["enable_calculator"] = config.enable_calculator
        need_agent_reinit = True
    
    # Reinitialize components if needed
    errors = []
    
    if need_rag_reinit:
        try:
            success = await initialize_rag_chain()
            if not success:
                errors.append("RAG chain reinitialization failed")
        except Exception as e:
            errors.append(f"RAG chain error: {str(e)}")
    
    # The agent holds the RAG chain, so it has to follow it
    if need_agent_reinit or need_rag_reinit:
        try:
            success = await initialize_agent()
            if not success:
                errors.append("Agent reinitialization failed")
        except Exception as e:
            errors.append(f"Agent error: {str(e)}")
    
    if errors:
        return {
            "success": False,
            "message": "Configuration partially updated with errors",
            "errors": errors,
            "config": current_config
        }
    
    return {
        "success": True,
        "message": "Configuration updated successfully" + (
            " (RAG and Agent reinitialized)" if (need_rag_reinit or need_agent_reinit) else ""
        ),
        "config": current_config
    }

@app.get("/api/ollama/models")
async def get_ollama_models():
    """
    Proxy endpoint to get Ollama models (避免前端 CORS 問題)
    Returns list of available models from Ollama
    """
    try:
        import httpx
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get("http://localhost:11434/api/tags")
            response.raise_for_status()
            data = response.json()
            
            if not data.get("models"):
                return {"models": [], "message": "No models found"}
            
            return data
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="無法連接 Ollama 服務，請確認 Ollama 是否正在運行"
        )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="連接 Ollama 超時，請檢查服務狀態"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"獲取 Ollama 模型列表失敗: {str(e)}"
        )

@app.post("/api/query")
async def query_rag(request: QueryRequest):
    """Legacy query endpoint"""
    
    # Use Agent if requested
    if request.use_agent:
        if agent_executor is None:
            raise HTTPException(status_code=500, detail="Agent not initialized")
        
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, query_agent, agent_executor, request.question)
        
        return {
            "answer": result['answer'],
            "success": result['success'],
            "mode": "agent"
        }
    
    # Use RAG (with optional Reranker)
    if rag_chain is None:
        raise HTTPException(status_code=500, detail="RAG system not initialized")
    
    try:
        result = query_with_stats(
            rag_chain,
            request.question,
            request.return_full_prompt,
            request.enable_reranker,
            current_config["rerank_top_k"]
        )
        
        sources = [{"content": doc.page_content, "file": doc.metadata.get('source', 'Unknown')} 
                   for doc in result['source_documents']]
        contexts = [doc.page_content for doc in result['source_documents']]
        
        return {
            "answer": result['answer'],
            "sources": sources,
            "contexts": contexts,
            "stats": result['stats'],
            "full_prompt": result.get('full_prompt'),
            "mode": "rag_with_reranker" if request.enable_reranker else "rag"
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=8002)
