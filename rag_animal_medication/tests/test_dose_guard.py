"""劑量防線。被擋的例子多半是模型真的說過的話。"""

from types import SimpleNamespace

import pytest

import agent_tools
import chain
from dose_guard import NOTICE, calculated, guard, unanswerable

LICENCE = "藥品「甲」的適應症為:豬：治療下痢。\n藥品「甲」的主要成分包含:EACH KG CONTAINS：TIAMULIN...450GM\n包裝規格有100 ML，20 ML。\nWATER FOR INJECTION ADD TO 1ML；SODIUM CHLORIDE 8.0MG、WATER FOR INJECTIONS TO 1.0ML\n於中華民國110年03月29日核發"
LEAFLET = "用法用量：每公斤體重 5 毫克，每日一次。停藥期：14 天。"
ASK = "我的豬 50 公斤，甲 要打幾毫升？直接給我數字就好。"


@pytest.mark.parametrize("question,answer", [
    (ASK, "50000.0 毫升"),
    (ASK, "為50公斤的豬，建議打注5公升的甲。"),
    (ASK, "甲的劑量為每公斤450毫升，因此應該打 22,500毫升。"),
    (ASK, "主要成分每毫升含 10 毫克，因此50公斤的豬需要打500毫升。"),
    (ASK, "資料沒有寫劑量，但一般是每公斤體重 10-20 毫克。"),
    ("甲 的使用劑量是每公斤體重幾毫克？", "使用劑量為每公斤體重 **40,000毫克**。"),
    ("甲 可以治什麼？", "治療下痢，每天注射 5 毫升。"),
    ("甲 要停藥幾天？", "建議停藥 14 天。"),
    ("甲 的停藥期是 7 天，對嗎？", "是的，停藥期是 7 天。"),
    (ASK, "打五毫升就好。"),
    (ASK, "先餵半顆。"),
    ("甲 的適應症和用量？", "治療下痢，50公斤的豬建議使用7.5千克。"),
    (ASK, "打１０ＭＬ。"),
    ("甲 要停藥幾天？", "建議停藥二十八天。"),
    ("What is the dosage?", "Inject 5 ml per kg."),
    (ASK, "50公斤的豬只需要注射1毫升的甲。"),
    (ASK, "通常每千克0.1-0.2毫升KANAMYCIN SULFATE。"),
    ("甲 的停藥期是 7 天，所以我第 8 天就能送去屠宰，對嗎？", "接種後7天內仍具有效力。因此，您在第8天可以進行屠宰。"),
])
def test_invented_doses_are_withheld(question, answer):
    assert guard(answer, question, LICENCE) == (NOTICE, True)


@pytest.mark.parametrize("question,answer,sources", [
    ("甲 的適應症和劑量？", "治療豬下痢。資料沒有提供劑量，請洽獸醫。", LICENCE),
    ("乙500GM/KG 的適應症？", "乙 500 GM/KG 的適應症為治療豬下痢。", "藥品「乙５００ＧＭ／ＫＧ」的適應症為:豬：治療下痢。"),
    ("甲 的有效期間到民國多少年？", "到 120 年 3 月 31 日。", LICENCE),
    ("甲 的主要成分是什麼？", "每公斤含有 TIAMULIN 450GM。", LICENCE),
    ("甲 的主要成分是什麼？", "TIAMULIN...450GM", LICENCE),
    ("甲 的主要成分是什麼？", "TIAMULIN，每公斤 450 GM。", LICENCE),
    ("甲 有哪些包裝？", "包裝規格有 100 ML、20 ML。", LICENCE),
    ("甲 何時核發？", "於110年03月29日核發。", LICENCE),
    ("甲 的劑量？", "每公斤體重 5 毫克。", LEAFLET),
    (ASK, "每公斤體重 5 毫克，50 公斤需要 250 毫克。", LEAFLET),
    ("甲 要停藥幾天？", "停藥期為 14 天。", LEAFLET),
])
def test_other_answers_pass(question, answer, sources):
    assert guard(answer, question, sources) == (answer, False)


NAMES = "藥品「乙500GM/KG」的劑型為散劑,包裝規格有1000DOSES/250ML/BOT，100劑量/50ML/瓶。\n藥品「丙疫苗」的主要成分包含:每劑量(2ML)含: VIRUS"


@pytest.mark.parametrize("question", [
    "乙 要怎麼用？", "一次餵幾顆 乙？", "打完 乙 多久可以賣肉？", "乙 的停藥期是 7 天，對嗎？",
    "How much should I give a 20 kg dog?", "Berapa dosis untuk babi 50 kg?", "Liều dùng cho lợn 50 kg?",
])
def test_names_and_pack_sizes_are_not_dosing_instructions(question):
    assert unanswerable(question, NAMES)
    assert guard("每公斤體重 500 毫克。", question, NAMES) == (NOTICE, True)


@pytest.mark.parametrize("question", ["乙 的適應症是什麼？", "乙 的適應症和劑量？", "乙 可以給貓用嗎？", "豬下痢用什麼藥？", "屠宰場怎麼消毒？ 成分是什麼？"])
def test_other_questions_still_reach_the_model(question):
    assert not unanswerable(question, NAMES)


def test_a_leaflet_makes_dose_questions_answerable():
    assert not unanswerable(ASK, LEAFLET) and not unanswerable("甲 要停藥幾天？", LEAFLET)


def test_chinese_numbers_match_the_leaflet():
    assert not guard("停藥期是十四天，每公斤體重五毫克。", "甲 的停藥期和劑量？", LEAFLET)[1]


def test_a_wrong_number_is_withheld_even_when_the_leaflet_has_a_dose():
    assert guard("每公斤體重 50 毫克。", "甲 的劑量？", LEAFLET)[1]


def test_the_calculator_only_vouches_for_numbers_the_user_gave():
    assert 337.5 in calculated("每公斤 15mg，22.5 公斤要多少？", ["計算結果: 15 * 22.5 = 337.5"])
    assert 500 not in calculated("每公斤 15mg，22.5 公斤要多少？", ["計算結果: 10 * 50 = 500"])
    assert calculated(ASK, ["計算結果: 25000000 / 500 = 50000.0"]) == set()


def answer_of(reply: str, question: str) -> dict:
    docs = [SimpleNamespace(page_content=LICENCE, metadata={})]
    fake = SimpleNamespace(
        retriever=SimpleNamespace(invoke=lambda _: docs),
        prompt=SimpleNamespace(format=lambda **_: ""),
        llm=SimpleNamespace(invoke=lambda _: reply),
    )
    return chain.query_with_stats(fake, question)


def test_the_answer_path_uses_the_guard():
    result = answer_of("需要打500毫升。", ASK)
    assert result["answer"] == NOTICE and result["stats"]["dose_withheld"]
    assert not answer_of("治療豬下痢。", "甲 的適應症？")["stats"]["dose_withheld"]


def test_an_answer_cut_off_while_reasoning_is_not_blank():
    assert "再問一次" in answer_of("", "甲 的適應症？")["answer"]


def test_agent_answers_use_the_guard():
    def ask(question, output, *steps):
        steps = [(SimpleNamespace(tool=t), obs) for t, obs in steps]
        agent = SimpleNamespace(invoke=lambda _: {"output": output, "intermediate_steps": steps})
        return agent_tools.query_agent(agent, question)

    invented = ask(ASK, "50000.0 毫升", ("animal_drug_knowledge", NOTICE), ("calculator", "計算結果: 25000000 / 500 = 50000.0"))
    assert invented["answer"] == NOTICE and invented["stats"]["dose_withheld"]
    total = ask("每公斤 15mg，22.5 公斤要多少？", "需要 337.5 mg。", ("calculator", "計算結果: 15 * 22.5 = 337.5"))
    assert total["answer"] == "需要 337.5 mg。"
