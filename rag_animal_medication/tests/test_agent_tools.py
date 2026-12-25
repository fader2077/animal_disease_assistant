from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

import agent_tools
from chain import complete_template


def test_calculator():
    assert agent_tools.calculator.invoke("15 * 22.5").endswith("= 337.5")


@pytest.mark.parametrize("expression", ["9**9**9**9", "__import__('os')", "1/0"])
def test_calculator_rejects(expression):
    assert agent_tools.calculator.invoke(expression).startswith("計算錯誤")


def test_agent_uses_the_given_prompt_and_tool_switches(monkeypatch):
    seen = {}
    monkeypatch.setattr(agent_tools, "create_react_agent", lambda **kwargs: seen.update(kwargs))
    agent_tools.create_animal_drug_agent(
        None, enable_web_search=False, enable_calculator=False, system_prompt="自訂提示詞"
    )
    assert seen["prompt"] == "自訂提示詞" + agent_tools.GROUNDING_RULES
    assert [tool.name for tool in seen["tools"]] == ["animal_drug_knowledge"]


def test_answers_without_a_tool_call_are_replaced_by_a_lookup():
    graph = SimpleNamespace(invoke=lambda _: {"messages": [AIMessage(content="編造的答案")]})
    lookup = SimpleNamespace(name="animal_drug_knowledge", invoke=lambda args: "查到：" + args["query"])
    result = agent_tools.query_agent(agent_tools.AgentWrapper(graph, [lookup]), "甲藥？")
    assert result["answer"] == "查到：甲藥？"
    assert result["stats"]["tools_used"] == 1


def test_custom_prompts_always_receive_the_context_and_question():
    assert complete_template("只依資料回答").format(context="資料", question="問題") == (
        "只依資料回答\n\n參考資料：\n資料\n\n問題：問題"
    )
    assert complete_template("{context}{question}") == "{context}{question}"
    assert complete_template('{context}{question} 用 {"答案": 1} 格式').format(context="甲", question="乙") == (
        '甲乙 用 {"答案": 1} 格式'
    )


def test_a_failed_tool_call_does_not_count_as_grounding():
    call = {"name": "duckduckgo_search", "args": {}, "id": "1"}
    messages = [
        AIMessage(content="", tool_calls=[call]),
        ToolMessage(content="Error: duckduckgo_search is not a valid tool", tool_call_id="1"),
        AIMessage(content="編造的答案"),
    ]
    graph = SimpleNamespace(invoke=lambda _: {"messages": messages})
    lookup = SimpleNamespace(name="animal_drug_knowledge", invoke=lambda args: "查到")
    assert agent_tools.AgentWrapper(graph, [lookup]).invoke({"input": "甲藥？"})["output"] == "查到"


def test_inline_reasoning_is_removed():
    call = {"name": "calculator", "args": {}, "id": "1"}
    messages = [
        AIMessage(content="", tool_calls=[call]),
        ToolMessage(content="計算結果: 1+1 = 2", tool_call_id="1"),
        AIMessage(content="<think>想一想</think>答案是 2"),
    ]
    graph = SimpleNamespace(invoke=lambda _: {"messages": messages})
    assert agent_tools.AgentWrapper(graph, [agent_tools.calculator]).invoke({"input": "1+1"})["output"] == "答案是 2"
