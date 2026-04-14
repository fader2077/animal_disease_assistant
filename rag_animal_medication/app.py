"""
Streamlit Web 介面 - 進階版
此檔案負責：
1. 提供友善的 Web UI 介面
2. 使用 session_state 儲存聊天紀錄
3. 顯示 AI 回答及參考來源
4. 顯示檢索到的完整上下文
5. 顯示效能統計資訊
6. 支援自訂 RAG 參數（溫度、Top-K、提示詞）
7. 提供除錯模式（顯示完整 Prompt）
8. 匯出對話功能
"""

import streamlit as st
import json
from datetime import datetime
from chain import load_rag_chain, query_with_stats, get_available_models, PROMPT_TEMPLATE
from config import *

# 設定頁面配置
st.set_page_config(
    page_title=PAGE_TITLE,
    page_icon=PAGE_ICON,
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自訂 CSS 樣式
st.markdown("""
<style>
    .source-box {
        background-color: #f0f2f6;
        padding: 10px;
        border-radius: 5px;
        margin: 5px 0;
        border-left: 3px solid #1f77b4;
    }
    .context-box {
        background-color: #fffacd;
        padding: 10px;
        border-radius: 5px;
        margin: 5px 0;
        border-left: 3px solid #ffa500;
    }
    .stats-box {
        background-color: #e8f4f8;
        padding: 8px;
        border-radius: 5px;
        margin: 5px 0;
        font-size: 0.9em;
    }
    .prompt-box {
        background-color: #f5f5f5;
        padding: 10px;
        border-radius: 5px;
        margin: 5px 0;
        font-family: monospace;
        font-size: 0.85em;
        border: 1px solid #ddd;
        white-space: pre-wrap;
    }
</style>
""", unsafe_allow_html=True)

# ===============================================================================
# 初始化 Session State
# ===============================================================================
if "messages" not in st.session_state:
    st.session_state.messages = []

if "rag_chain" not in st.session_state:
    st.session_state.rag_chain = None

if "chain_params" not in st.session_state:
    st.session_state.chain_params = {
        "model": LLM_MODEL,
        "temperature": LLM_TEMPERATURE,
        "top_k": RETRIEVAL_K,
        "custom_prompt": PROMPT_TEMPLATE
    }

if "show_debug" not in st.session_state:
    st.session_state.show_debug = False

if "show_context" not in st.session_state:
    st.session_state.show_context = True

if "show_stats" not in st.session_state:
    st.session_state.show_stats = True

# ===============================================================================
# 側邊欄 - 控制面板
# ===============================================================================
with st.sidebar:
    st.title(SIDEBAR_TITLE)
    st.markdown("---")
    
    # 🔄 新增對話按鈕
    if st.button("🔄 新增對話", type="primary", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    
    st.markdown("---")
    
    # 🎛️ RAG 參數設定
    st.subheader("🎛️ RAG 參數設定")
    
    # 獲取可用模型
    available_models = get_available_models()
    if not available_models:
        available_models = [LLM_MODEL]
    
    # 模型選擇
    model_index = 0
    if st.session_state.chain_params["model"] in available_models:
        model_index = available_models.index(st.session_state.chain_params["model"])
    
    selected_model = st.selectbox(
        "🤖 選擇 LLM 模型",
        available_models,
        index=model_index,
        help="選擇要使用的 Ollama LLM 模型"
    )
    
    # 溫度設定
    temperature = st.slider(
        "🌡️ Temperature",
        min_value=0.0,
        max_value=1.0,
        value=st.session_state.chain_params["temperature"],
        step=0.1,
        help="較低的溫度會產生更保守、穩定的回答；較高的溫度會產生更有創意的回答"
    )
    
    # Top-K 設定
    top_k = st.slider(
        "📊 Top-K 檢索數量",
        min_value=1,
        max_value=10,
        value=st.session_state.chain_params["top_k"],
        step=1,
        help="檢索最相關的 K 個文件片段"
    )
    
    # 自訂系統提示詞
    with st.expander("📝 自訂系統提示詞", expanded=False):
        custom_prompt = st.text_area(
            "編輯提示詞模板",
            value=st.session_state.chain_params["custom_prompt"],
            height=200,
            help="必須包含 {context} 和 {question} 兩個變數"
        )
        
        if st.button("💾 儲存提示詞"):
            st.session_state.chain_params["custom_prompt"] = custom_prompt
            st.success("✅ 提示詞已儲存！")
        
        if st.button("🔄 重置為預設"):
            st.session_state.chain_params["custom_prompt"] = PROMPT_TEMPLATE
            st.success("✅ 已重置為預設提示詞！")
            st.rerun()
    
    # 檢查參數是否變更
    params_changed = (
        selected_model != st.session_state.chain_params["model"] or
        temperature != st.session_state.chain_params["temperature"] or
        top_k != st.session_state.chain_params["top_k"]
    )
    
    if params_changed:
        if st.button("⚙️ 套用新參數", type="primary", use_container_width=True):
            st.session_state.chain_params["model"] = selected_model
            st.session_state.chain_params["temperature"] = temperature
            st.session_state.chain_params["top_k"] = top_k
            st.session_state.rag_chain = None  # 強制重新載入 chain
            st.success("✅ 參數已更新，將重新載入 RAG Chain")
            st.rerun()
    
    st.markdown("---")
    
    # 🐛 除錯選項
    st.subheader("🐛 除錯選項")
    
    show_context = st.checkbox(
        "顯示檢索到的上下文",
        value=st.session_state.show_context,
        help="展示 RAG 系統從知識庫檢索到的文本片段"
    )
    st.session_state.show_context = show_context
    
    show_stats = st.checkbox(
        "顯示效能統計",
        value=st.session_state.show_stats,
        help="顯示檢索時間、生成時間等效能指標"
    )
    st.session_state.show_stats = show_stats
    
    show_debug = st.checkbox(
        "顯示完整 Prompt (除錯模式)",
        value=st.session_state.show_debug,
        help="顯示發送給 LLM 的完整提示詞"
    )
    st.session_state.show_debug = show_debug
    
    st.markdown("---")
    
    # 💡 範例問題
    st.subheader("💡 範例問題")
    for q in EXAMPLE_QUESTIONS:
        if st.button(q, key=f"example_{q}", use_container_width=True):
            st.session_state.messages.append({"role": "user", "content": q})
            st.rerun()
    
    st.markdown("---")
    
    # 📤 匯出對話
    if st.session_state.messages:
        if st.button("📤 匯出對話", use_container_width=True):
            export_data = {
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "parameters": st.session_state.chain_params,
                "messages": st.session_state.messages
            }
            
            # 建立 Markdown 格式
            md_content = f"# 動物用藥專家系統 - 對話紀錄\n\n"
            md_content += f"**匯出時間：** {export_data['timestamp']}\n\n"
            md_content += f"**模型設定：** {export_data['parameters']['model']}\n"
            md_content += f"**溫度：** {export_data['parameters']['temperature']}\n"
            md_content += f"**Top-K：** {export_data['parameters']['top_k']}\n\n"
            md_content += "---\n\n"
            
            for msg in st.session_state.messages:
                role = "👤 使用者" if msg["role"] == "user" else "🤖 AI 助理"
                md_content += f"### {role}\n\n{msg['content']}\n\n"
                
                if "sources" in msg:
                    md_content += "**參考來源：**\n\n"
                    for i, source in enumerate(msg["sources"], 1):
                        md_content += f"[來源 {i}] {source['file']}\n"
                    md_content += "\n"
                
                if "stats" in msg:
                    md_content += f"**效能統計：** 檢索 {msg['stats']['retrieval_time']}s | "
                    md_content += f"生成 {msg['stats']['llm_time']}s | "
                    md_content += f"總計 {msg['stats']['total_time']}s\n\n"
                
                md_content += "---\n\n"
            
            st.download_button(
                label="💾 下載對話 (Markdown)",
                data=md_content,
                file_name=f"chat_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                mime="text/markdown",
                use_container_width=True
            )
    
    st.markdown("---")
    
    # ℹ️ 系統資訊
    st.subheader("📋 系統資訊")
    st.info(SYSTEM_INFO)

# ===============================================================================
# 主要內容區
# ===============================================================================
st.title(f"{PAGE_ICON} {PAGE_TITLE}")
st.markdown("### 💬 與 AI 助理對話")
st.markdown("---")

# 載入 RAG Chain (如果尚未載入或參數已變更)
if st.session_state.rag_chain is None:
    with st.spinner("🔄 正在載入動物用藥專家系統..."):
        try:
            st.session_state.rag_chain = load_rag_chain(
                model_name=st.session_state.chain_params["model"],
                temperature=st.session_state.chain_params["temperature"],
                retrieval_k=st.session_state.chain_params["top_k"],
                custom_prompt=st.session_state.chain_params["custom_prompt"]
            )
            st.success("✅ 系統已就緒！")
        except Exception as e:
            st.error(f"❌ 系統載入失敗：{str(e)}")
            st.info("💡 請確認：\n1. 已執行 ingest.py 建立索引\n2. Ollama 服務正在運行\n3. 已安裝所需模型")
            st.stop()

# 顯示對話歷史
for idx, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        # 一鍵複製按鈕（僅限 AI 回答）
        if message["role"] == "assistant":
            if st.button("📋 複製答案", key=f"copy_{idx}", help="複製答案到剪貼簿"):
                st.code(message["content"], language="text")
        
        # 顯示檢索到的上下文
        if "contexts" in message and st.session_state.show_context:
            with st.expander("🔍 顯示檢索到的上下文 (RAG 內部)", expanded=False):
                for i, ctx in enumerate(message["contexts"], 1):
                    st.markdown(f"""
                    <div class="context-box">
                        <strong>📄 上下文片段 {i}</strong><br>
                        {ctx}
                    </div>
                    """, unsafe_allow_html=True)
        
        # 顯示參考來源
        if "sources" in message:
            with st.expander(f"📖 查看 {len(message['sources'])} 個參考來源", expanded=False):
                for i, source in enumerate(message["sources"], 1):
                    st.markdown(f"""
                    <div class="source-box">
                        <strong>📌 來源 {i}</strong><br>
                        <code>{source['file']}</code><br><br>
                        {source['content']}
                    </div>
                    """, unsafe_allow_html=True)
        
        # 顯示效能統計
        if "stats" in message and st.session_state.show_stats:
            st.markdown(f"""
            <div class="stats-box">
                ⚡ <strong>效能統計：</strong>
                檢索 {message['stats']['retrieval_time']}s | 
                生成 {message['stats']['llm_time']}s | 
                總計 {message['stats']['total_time']}s | 
                來源數量 {message['stats']['num_sources']}
            </div>
            """, unsafe_allow_html=True)
        
        # 顯示完整 Prompt (除錯模式)
        if "full_prompt" in message and st.session_state.show_debug and message["full_prompt"]:
            with st.expander("🐛 完整 Prompt (除錯模式)", expanded=False):
                st.markdown(f"""
                <div class="prompt-box">{message['full_prompt']}</div>
                """, unsafe_allow_html=True)

# 使用者輸入
if prompt := st.chat_input("請輸入您的問題..."):
    # 顯示使用者訊息
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # 顯示 AI 回應
    with st.chat_message("assistant"):
        with st.spinner("🤔 AI 正在思考中..."):
            try:
                # 查詢 RAG 系統（使用進階查詢）
                result = query_with_stats(
                    st.session_state.rag_chain,
                    prompt,
                    return_full_prompt=st.session_state.show_debug
                )
                
                answer = result['answer']
                source_docs = result['source_documents']
                stats = result['stats']
                full_prompt = result.get('full_prompt')
                
                # 顯示答案
                st.markdown(answer)
                
                # 整理來源資訊
                sources = []
                contexts = []
                for doc in source_docs:
                    sources.append({
                        "content": doc.page_content,
                        "file": doc.metadata.get('source', '未知')
                    })
                    contexts.append(doc.page_content)
                
                # 一鍵複製按鈕
                if st.button("📋 複製答案", key=f"copy_current", help="複製答案到剪貼簿"):
                    st.code(answer, language="text")
                
                # 顯示檢索到的上下文
                if st.session_state.show_context:
                    with st.expander("🔍 顯示檢索到的上下文 (RAG 內部)", expanded=False):
                        for i, ctx in enumerate(contexts, 1):
                            st.markdown(f"""
                            <div class="context-box">
                                <strong>📄 上下文片段 {i}</strong><br>
                                {ctx}
                            </div>
                            """, unsafe_allow_html=True)
                
                # 顯示參考來源
                if sources:
                    with st.expander(f"📖 查看 {len(sources)} 個參考來源", expanded=False):
                        for i, source in enumerate(sources, 1):
                            st.markdown(f"""
                            <div class="source-box">
                                <strong>📌 來源 {i}</strong><br>
                                <code>{source['file']}</code><br><br>
                                {source['content']}
                            </div>
                            """, unsafe_allow_html=True)
                
                # 顯示效能統計
                if st.session_state.show_stats:
                    st.markdown(f"""
                    <div class="stats-box">
                        ⚡ <strong>效能統計：</strong>
                        檢索 {stats['retrieval_time']}s | 
                        生成 {stats['llm_time']}s | 
                        總計 {stats['total_time']}s | 
                        來源數量 {stats['num_sources']}
                    </div>
                    """, unsafe_allow_html=True)
                
                # 顯示完整 Prompt (除錯模式)
                if st.session_state.show_debug and full_prompt:
                    with st.expander("🐛 完整 Prompt (除錯模式)", expanded=False):
                        st.markdown(f"""
                        <div class="prompt-box">{full_prompt}</div>
                        """, unsafe_allow_html=True)
                
                # 儲存到對話歷史
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "sources": sources,
                    "contexts": contexts,
                    "stats": stats,
                    "full_prompt": full_prompt
                })
                
            except Exception as e:
                import traceback
                error_msg = f"❌ 發生錯誤：{str(e)}\n\n```\n{traceback.format_exc()}\n```"
                st.error(error_msg)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": error_msg
                })

# 頁尾
st.markdown("---")
st.markdown(FOOTER_TEXT, unsafe_allow_html=True)
