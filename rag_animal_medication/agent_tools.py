"""
Agent Tools Module - Multi-Tool Agent for RAG System
此模組負責：
1. 將 RAG 系統包裝為 LangChain Tool
2. 整合 Web Search 工具
3. 整合 Calculator 工具
4. 建立 ReAct Agent 進行多工具協作
"""

from typing import Optional, Type, Any, List
from langchain.tools import BaseTool, Tool
from langchain.callbacks.manager import CallbackManagerForToolRun
from langchain.agents import AgentExecutor, create_react_agent
from langchain.prompts import PromptTemplate
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_community.utilities import DuckDuckGoSearchAPIWrapper
from langchain.chains import LLMMathChain
from langchain_community.llms import Ollama
from pydantic import BaseModel, Field
from chain import query_with_stats, clean_latex_symbols


# ============================================================================
# Tool 1: RAG Animal Drug Tool
# ============================================================================

class AnimalDrugInput(BaseModel):
    """RAG 工具的輸入模型"""
    query: str = Field(description="關於動物用藥的問題")


class AnimalDrugTool(BaseTool):
    """動物用藥知識庫查詢工具"""
    
    name: str = "animal_drug_knowledge"
    description: str = (
        "用於查詢動物用藥相關知識的專業資料庫。"
        "適用於：藥物適應症、用法用量、主要成分、副作用等問題。"
        "輸入應該是一個關於動物用藥的具體問題。"
    )
    args_schema: Type[BaseModel] = AnimalDrugInput
    qa_chain: Any = None  # RAG chain instance
    
    def _run(
        self,
        query: str,
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """執行 RAG 查詢"""
        
        if self.qa_chain is None:
            return "❌ RAG 系統尚未初始化"
        
        # 清理查詢字符串（移除多餘空白和換行）
        query = query.strip() if query else ""
        if not query:
            return "❌ 請提供有效的查詢問題"
        
        try:
            result = query_with_stats(self.qa_chain, query)
            answer = result['answer']
            
            # 附加來源資訊
            sources = result.get('source_documents', [])
            if sources:
                answer += f"\n\n📚 參考來源：{len(sources)} 份文件"
            
            return answer
        
        except Exception as e:
            return f"❌ RAG 查詢失敗：{str(e)}"


# ============================================================================
# Tool 2: Web Search Tool
# ============================================================================

def create_web_search_tool() -> Tool:
    """建立 Web 搜尋工具（使用 DuckDuckGo）"""
    
    # 初始化 DuckDuckGo 搜尋
    search = DuckDuckGoSearchAPIWrapper(
        max_results=3,
        region="zh-tw"
    )
    
    tool = Tool(
        name="web_search",
        description=(
            "用於搜尋即時資訊、最新新聞、或知識庫中沒有的外部資料。"
            "適用於：藥物最新研究、新聞、市場價格等問題。"
            "輸入應該是一個搜尋關鍵字或問題。"
        ),
        func=search.run
    )
    
    return tool


# ============================================================================
# Tool 3: Calculator Tool
# ============================================================================

def create_calculator_tool(llm: Ollama) -> Tool:
    """建立數學計算工具"""
    
    llm_math = LLMMathChain.from_llm(llm=llm)
    
    tool = Tool(
        name="calculator",
        description=(
            "用於執行數學計算。"
            "適用於：劑量計算、單位換算、數值比較等問題。"
            "輸入應該是一個數學表達式或計算問題。"
        ),
        func=llm_math.run
    )
    
    return tool


# ============================================================================
# Agent Creation
# ============================================================================

# ReAct Agent 提示詞模板
REACT_PROMPT_TEMPLATE = """你是一個專業的動物用藥專家助理。

可用工具：
{tools}

工具名稱：{tool_names}

回答格式（嚴格遵守）：
Question: 問題
Thought: 思考該使用哪個工具
Action: 工具名稱（必須是 {tool_names} 之一）
Action Input: 工具輸入
Observation: 工具輸出（由系統提供）
... (可重複)
Thought: 我知道答案了
Final Answer: 最終答案（繁體中文）

範例：
Question: 效美素-100 的適應症是什麼？
Thought: 這是動物用藥問題，我應該使用 animal_drug_knowledge 工具查詢知識庫
Action: animal_drug_knowledge
Action Input: 效美素-100 的適應症
Observation: 效美素-100 適用於豬、雞的呼吸道感染...
Thought: 我從知識庫獲得了答案
Final Answer: 效美素-100 的適應症是...（來源：知識庫）

重要規則：
1. 動物用藥問題必須先用 animal_drug_knowledge
2. 知識庫找不到才用 web_search
3. 數學計算用 calculator
4. 答案最後要註明來源

開始！

Question: {input}
Thought: {agent_scratchpad}"""


def create_animal_drug_agent(
    qa_chain,
    model_name: str = "deepseek-r1:8b-llama-distill-q4_K_M",
    temperature: float = 0.7,
    enable_web_search: bool = True,
    enable_calculator: bool = True
) -> AgentExecutor:
    """建立動物用藥多工具 Agent
    
    Args:
        qa_chain: RAG chain instance
        model_name: LLM 模型名稱
        temperature: LLM 溫度
        enable_web_search: 是否啟用網路搜尋
        enable_calculator: 是否啟用計算器
    
    Returns:
        AgentExecutor instance
    """
    
    print("🤖 建立 Agent 系統...")
    
    # 初始化 LLM
    llm = Ollama(model=model_name, temperature=temperature)
    
    # 建立工具列表
    tools = []
    
    # 1. RAG 工具（核心）
    rag_tool = AnimalDrugTool()
    rag_tool.qa_chain = qa_chain
    tools.append(rag_tool)
    print("   ✅ RAG 工具已加入")
    
    # 2. Web Search 工具
    if enable_web_search:
        try:
            web_search_tool = create_web_search_tool()
            tools.append(web_search_tool)
            print("   ✅ Web Search 工具已加入")
        except Exception as e:
            print(f"   ⚠️ Web Search 工具載入失敗：{str(e)}")
    
    # 3. Calculator 工具
    if enable_calculator:
        try:
            calculator_tool = create_calculator_tool(llm)
            tools.append(calculator_tool)
            print("   ✅ Calculator 工具已加入")
        except Exception as e:
            print(f"   ⚠️ Calculator 工具載入失敗：{str(e)}")
    
    # 建立提示詞
    prompt = PromptTemplate(
        template=REACT_PROMPT_TEMPLATE,
        input_variables=["input", "agent_scratchpad", "tools", "tool_names"]
    )
    
    # 建立 Agent
    agent = create_react_agent(
        llm=llm,
        tools=tools,
        prompt=prompt
    )
    
    # 建立 Agent Executor
    agent_executor = AgentExecutor.from_agent_and_tools(
        agent=agent,
        tools=tools,
        verbose=True,
        handle_parsing_errors=True,
        max_iterations=5
    )
    
    print(f"✅ Agent 系統建立完成！(共 {len(tools)} 個工具)\n")
    
    return agent_executor


def query_agent(agent_executor: AgentExecutor, question: str) -> dict:
    """使用 Agent 查詢
    
    Args:
        agent_executor: Agent executor instance
        question: 使用者問題
    
    Returns:
        包含答案、中間步驟、時間統計和來源文件的字典
    """
    import time
    
    try:
        start_time = time.time()
        result = agent_executor.invoke({"input": question})
        total_time = time.time() - start_time
        
        # 清理答案中的 LaTeX 符號
        answer = result.get("output", "無法獲得答案")
        answer = clean_latex_symbols(answer)
        
        # 提取來源文件（從 RAG 工具的輸出中提取）
        sources = []
        intermediate_steps = result.get("intermediate_steps", [])
        
        # 追蹤各工具的使用時間（估計值）
        tool_times = {
            "retrieval_time": 0,
            "web_search_time": 0,
            "calculator_time": 0,
            "llm_time": 0
        }
        
        # 估算每個工具的執行時間（根據中間步驟數量分配）
        num_steps = len(intermediate_steps)
        if num_steps > 0:
            avg_step_time = total_time * 0.7 / num_steps  # 70% 時間分配給工具執行
            tool_times["llm_time"] = round(total_time * 0.3, 3)  # 30% 給 LLM 思考
        
        for step in intermediate_steps:
            if len(step) >= 2:
                action, observation = step[0], step[1]
                # 如果使用了 animal_drug_knowledge 工具
                if hasattr(action, 'tool') and action.tool == 'animal_drug_knowledge':
                    tool_times["retrieval_time"] += avg_step_time if num_steps > 0 else 0
                    # observation 是 RAG 查詢的結果
                    if isinstance(observation, str):
                        # 清理觀察結果並添加到來源
                        cleaned_obs = observation[:500] if len(observation) > 500 else observation
                        sources.append({
                            "content": cleaned_obs,
                            "file": "📚 知識庫查詢結果",
                            "tool": "animal_drug_knowledge"
                        })
                # 如果使用了 web_search 工具
                elif hasattr(action, 'tool') and action.tool == 'web_search':
                    tool_times["web_search_time"] += avg_step_time if num_steps > 0 else 0
                    if isinstance(observation, str):
                        # 網路搜尋結果添加到來源
                        sources.append({
                            "content": str(observation)[:500] if len(str(observation)) > 500 else str(observation),
                            "file": "🌐 網路搜尋結果",
                            "tool": "web_search"
                        })
                # 如果使用了 calculator 工具
                elif hasattr(action, 'tool') and action.tool == 'calculator':
                    tool_times["calculator_time"] += avg_step_time if num_steps > 0 else 0
                    if isinstance(observation, str):
                        sources.append({
                            "content": f"計算: {action.tool_input} = {observation}",
                            "file": "🧮 計算結果",
                            "tool": "calculator"
                        })
        
        # 構建詳細的統計資訊
        return {
            "answer": answer,
            "intermediate_steps": intermediate_steps,
            "sources": sources,
            "stats": {
                "total_time": round(total_time, 2),
                "retrieval_time": round(tool_times["retrieval_time"], 3),
                "web_search_time": round(tool_times["web_search_time"], 3),
                "llm_time": round(tool_times["llm_time"], 3),
                "mode": "agent",
                "tools_used": num_steps,
                "num_sources": len(sources)
            },
            "success": True
        }
    
    except Exception as e:
        return {
            "answer": f"❌ Agent 執行失敗：{str(e)}",
            "intermediate_steps": [],
            "sources": [],
            "stats": {"total_time": 0, "mode": "agent", "tools_used": 0},
            "success": False
        }


if __name__ == "__main__":
    """測試 Agent 系統"""
    
    print("="*60)
    print("🧪 Agent 工具模組測試")
    print("="*60 + "\n")
    
    try:
        # 載入 RAG Chain
        from chain import load_rag_chain
        qa_chain = load_rag_chain()
        
        # 建立 Agent
        agent = create_animal_drug_agent(
            qa_chain,
            enable_web_search=True,
            enable_calculator=True
        )
        
        # 測試問題
        test_questions = [
            "效美素-100 的適應症是什麼？",  # RAG 工具
            "15mg 乘以 22.5kg 等於多少？",  # Calculator 工具
            "DeepSeek 最新的模型是什麼？"  # Web Search 工具
        ]
        
        for i, question in enumerate(test_questions, 1):
            print(f"\n{'='*60}")
            print(f"測試 {i}/{len(test_questions)}: {question}")
            print(f"{'='*60}\n")
            
            result = query_agent(agent, question)
            
            print(f"\n💡 最終答案：")
            print(result['answer'])
            print("\n")
    
    except Exception as e:
        print(f"\n❌ 測試失敗：{str(e)}")
        print("\n💡 請確認：")
        print("   1. RAG 系統是否已初始化？")
        print("   2. Ollama 服務是否正在運行？")
