"""
Agent Tools Module - Multi-Tool Agent for RAG System (LangGraph v1.x)
此模組負責：
1. 將 RAG 系統包裝為 LangChain Tool
2. 整合 Web Search 工具
3. 整合 Calculator 工具
4. 建立 LangGraph ReAct Agent 進行多工具協作
"""

import re
from typing import Optional, Type, Any, List
from langchain_core.tools import BaseTool, tool
from langchain_core.callbacks.manager import CallbackManagerForToolRun
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_community.utilities import DuckDuckGoSearchAPIWrapper
from langchain_ollama import ChatOllama, OllamaLLM as Ollama
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langgraph.prebuilt import create_react_agent
from pydantic import BaseModel, Field
from chain import query_with_stats, clean_latex_symbols
from dose_guard import calculated, guard
from config import AGENT_MODEL, LLM_MAX_TOKENS, LLM_TEMPERATURE


# ============================================================================
# Tool 1: RAG Animal Drug Tool (class-based for qa_chain injection)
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
        if self.qa_chain is None:
            return "❌ RAG 系統尚未初始化"
        query = query.strip() if query else ""
        if not query:
            return "❌ 請提供有效的查詢問題"
        try:
            result = query_with_stats(self.qa_chain, query)
            answer = result['answer']
            sources = result.get('source_documents', [])
            if sources:
                answer += f"\n\n📚 參考來源：{len(sources)} 份文件"
            return answer
        except Exception as e:
            return f"❌ RAG 查詢失敗：{str(e)}"


# ============================================================================
# Tool 2: Web Search Tool
# ============================================================================

def create_web_search_tool() -> BaseTool:
    """建立 Web 搜尋工具（使用 DuckDuckGo）"""
    search = DuckDuckGoSearchAPIWrapper(max_results=3, region="zh-tw")
    return DuckDuckGoSearchRun(api_wrapper=search)


# ============================================================================
# Tool 3: Calculator Tool
# ============================================================================

# ============================================================================
# Tool 3: Calculator Tool  (Python eval — no LLMMathChain needed)
# ============================================================================

@tool
def calculator(expression: str) -> str:
    """
    執行安全的數學計算。
    輸入一個數學表達式，例如 '15 * 22.5' 或 '1000 / 4'。
    """
    try:
        # Only allow safe numeric operations
        allowed = set("0123456789+-*/().% ")
        if not all(c in allowed for c in expression) or "**" in expression:
            return "計算錯誤: 只允許基本數學運算符號"
        result = eval(expression, {"__builtins__": {}}, {})  # nosec: restricted
        return f"計算結果: {expression} = {result}"
    except Exception as e:
        return f"計算錯誤: {e}"


# ============================================================================
# Agent Wrapper — wraps LangGraph CompiledGraph to keep same call interface
# ============================================================================

class _FakeAction:
    def __init__(self, name, inp):
        self.tool = name
        self.tool_input = inp


class AgentWrapper:
    """
    包裝 LangGraph CompiledStateGraph，提供與舊 AgentExecutor 相容的
    .invoke({"input": question}) → {"output": str, "intermediate_steps": [...]}
    介面。
    """
    def __init__(self, graph, tools_list: list):
        self._graph = graph
        self._tools = {t.name: t for t in tools_list}

    def invoke(self, inputs: dict) -> dict:
        question = inputs.get("input", "")
        result = self._graph.invoke({"messages": [HumanMessage(content=question)]})
        messages = result.get("messages", [])

        # Extract final AI answer (last AIMessage without tool_calls)
        output = ""
        for msg in reversed(messages):
            if isinstance(msg, AIMessage):
                if not getattr(msg, "tool_calls", None):
                    output = re.sub(r"<think>.*?</think>", "", msg.content, flags=re.S).strip()
                    break

        # Build intermediate_steps list compatible with old format
        intermediate_steps = []
        for i, msg in enumerate(messages):
            if isinstance(msg, AIMessage) and getattr(msg, "tool_calls", None):
                for tc in msg.tool_calls:
                    # Find matching ToolMessage
                    obs = ""
                    for later_msg in messages[i+1:]:
                        if isinstance(later_msg, ToolMessage) and later_msg.tool_call_id == tc["id"]:
                            obs = later_msg.content
                            break

                    intermediate_steps.append((_FakeAction(tc["name"], tc["args"]), obs))

        # 沒有任何工具成功回傳結果時，答案沒有依據（實測會編造適應症與成分），改用知識庫回答
        if not any(action.tool in self._tools and obs and not obs.startswith(("❌", "計算錯誤", "Error"))
                   for action, obs in intermediate_steps):
            output = self._tools["animal_drug_knowledge"].invoke({"query": question})
            intermediate_steps.append((_FakeAction("animal_drug_knowledge", {"query": question}), output))

        return {"output": output, "intermediate_steps": intermediate_steps}


# 不論提示詞是否自訂都會附加
GROUNDING_RULES = (
    "\n\n規則：\n"
    "- 藥品資訊只能來自工具結果，不可補充工具沒有提到的用途、分類、劑量或注意事項。\n"
    "- 成分名稱照工具結果的原文，不要自行翻譯。\n"
    "- 工具查無資料時，直接說明查無資料。"
)


# ============================================================================
# Agent Creation (LangGraph)
# ============================================================================

def create_animal_drug_agent(
    qa_chain,
    model_name: str = AGENT_MODEL,
    temperature: float = LLM_TEMPERATURE,
    enable_web_search: bool = True,
    enable_calculator: bool = True,
    system_prompt: Optional[str] = None
) -> "AgentWrapper":
    """建立動物用藥多工具 Agent (LangGraph v2)

    Args:
        qa_chain: RAG chain instance
        model_name: LLM 模型名稱
        temperature: LLM 溫度
        enable_web_search: 是否啟用網路搜尋
        enable_calculator: 是否啟用計算器
        system_prompt: 自訂代理提示詞（可選）

    Returns:
        AgentWrapper instance (same interface as old AgentExecutor)
    """

    print("🤖 建立 Agent 系統 (LangGraph)...")

    # LangGraph requires a ChatModel (tool-calling)
    chat_llm = ChatOllama(model=model_name, temperature=temperature, num_ctx=8192, num_predict=LLM_MAX_TOKENS)

    # Build tools list
    tools: List[BaseTool] = []

    # 1. RAG tool
    rag_tool = AnimalDrugTool()
    rag_tool.qa_chain = qa_chain
    tools.append(rag_tool)
    print("   ✅ RAG 工具已加入")

    # 2. Web Search tool
    if enable_web_search:
        try:
            web_tool = create_web_search_tool()
            tools.append(web_tool)
            print("   ✅ Web Search 工具已加入")
        except Exception as e:
            print(f"   ⚠️ Web Search 工具載入失敗：{e}")

    # 3. Calculator tool
    if enable_calculator:
        tools.append(calculator)
        print("   ✅ Calculator 工具已加入")

    system_prompt = system_prompt or (
        "你是一個專業的動物用藥專家助理。請使用可用工具回答問題。\n"
        "動物用藥問題優先使用 animal_drug_knowledge；\n"
        "知識庫找不到時才用 duckduckgo_search；\n"
        "數學計算使用 calculator。\n"
        "請以繁體中文回答。"
    )
    system_prompt += GROUNDING_RULES

    # LangGraph create_react_agent
    graph = create_react_agent(
        model=chat_llm,
        tools=tools,
        prompt=system_prompt,
    )

    wrapper = AgentWrapper(graph, tools)
    print(f"✅ Agent 系統建立完成！(共 {len(tools)} 個工具)\n")
    return wrapper


def query_agent(agent_executor, question: str) -> dict:
    """使用 Agent 查詢（介面與舊版相容）

    Args:
        agent_executor: AgentWrapper instance
        question: 使用者問題

    Returns:
        包含答案、中間步驟、時間統計和來源文件的字典
    """
    import time

    try:
        start_time = time.time()
        result = agent_executor.invoke({"input": question})
        total_time = time.time() - start_time

        answer = clean_latex_symbols(result.get("output", "無法獲得答案"))
        intermediate_steps = result.get("intermediate_steps", [])
        # 計算機只會算，不算依據，除非算的是使用者自己給的劑量
        outputs = [(action.tool == "calculator", str(obs)) for action, obs in intermediate_steps]
        answer, dose_withheld = guard(
            answer, question, "\n".join(obs for is_sum, obs in outputs if not is_sum),
            calculated(question, [obs for is_sum, obs in outputs if is_sum]),
        )
        num_steps = len(intermediate_steps)

        sources = []
        tool_times = {
            "retrieval_time": 0.0,
            "web_search_time": 0.0,
            "calculator_time": 0.0,
            "llm_time": round(total_time * 0.3, 3),
        }
        avg_step_time = (total_time * 0.7 / num_steps) if num_steps > 0 else 0

        for action, observation in intermediate_steps:
            tool_name = getattr(action, "tool", "")
            obs_str = str(observation)

            if tool_name == "animal_drug_knowledge":
                tool_times["retrieval_time"] += avg_step_time
                sources.append({
                    "content": obs_str[:500],
                    "file": "📚 知識庫查詢結果",
                    "tool": tool_name,
                })
            elif tool_name in ("web_search", "duckduckgo_search"):
                tool_times["web_search_time"] += avg_step_time
                sources.append({
                    "content": obs_str[:500],
                    "file": "🌐 網路搜尋結果",
                    "tool": "web_search",
                })
            elif tool_name == "calculator":
                tool_times["calculator_time"] += avg_step_time
                sources.append({
                    "content": obs_str[:200],
                    "file": "🧮 計算結果",
                    "tool": tool_name,
                })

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
                "num_sources": len(sources),
                "dose_withheld": dose_withheld,
            },
            "success": True,
        }

    except Exception as e:
        return {
            "answer": f"❌ Agent 執行失敗：{str(e)}",
            "intermediate_steps": [],
            "sources": [],
            "stats": {"total_time": 0, "mode": "agent", "tools_used": 0},
            "success": False,
        }


if __name__ == "__main__":
    print("="*60)
    print("🧪 Agent 工具模組測試")
    print("="*60 + "\n")

    try:
        from chain import load_rag_chain
        qa_chain = load_rag_chain()
        agent = create_animal_drug_agent(qa_chain)

        test_questions = [
            "效美素-100 的適應症是什麼？",
            "15mg 乘以 22.5kg 等於多少？",
        ]

        for i, question in enumerate(test_questions, 1):
            print(f"\n[{i}] {question}")
            result = query_agent(agent, question)
            print(f"答案：{result['answer'][:200]}")

    except Exception as e:
        print(f"❌ 測試失敗：{e}")
