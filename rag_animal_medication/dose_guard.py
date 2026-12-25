"""
劑量防線：資料沒有記載的劑量與停藥天數，不能出現在回答裡。

許可證資料幾乎沒有劑量，停藥期也只有個位數的例子，但使用者催促時模型仍會編出數字。提示詞擋不住，
介面又能換模型，所以在程式裡檢查，分兩層：

1. unanswerable：只問劑量或停藥期，而資料沒有記載時，直接回答查無資料，不問模型。
2. guard：其他回答若說出劑量或停藥天數，數字必須在資料的用法說明裡找得到，否則整段不給。

寧可多擋。藥名、包裝與成分裡的「500GM/KG」「1000DOSES/250ML」「每劑量(2ML)含」不能當作依據，
何況檢索結果會混入別的藥。
"""

import re
import unicodedata

NOTICE = "根據我現有的資料，無法回答這個問題。資料沒有記載這個藥的劑量或停藥期，請詢問獸醫師，或查看藥品仿單。"

_NUMBER = r"\d+(?:,\d{3})*(?:\.\d+)?"
_UNIT = r"(?:(?:mg|mcg|µg|ug|gm?|ml|cc|iu|l|tablets?|pills?)(?![a-z])|毫克|微克|公克|克|毫升|公升|單位|錠|顆|滴|支|瓶|匙|包(?!裝))"
_AMOUNT = re.compile(rf"{_NUMBER}\s*(?:[~～至到-]\s*{_NUMBER}\s*)?{_UNIT}", re.I)
_KILOS = re.compile(rf"{_NUMBER}\s*(?:公斤|千克|kg)", re.I)
_DAYS = re.compile(rf"(?<![月\d]){_NUMBER}\s*(?:[~～至到-]\s*\d+\s*)?(?:天|日|週|周|個月|小時|days?|hours?|weeks?|hari|ngày)", re.I)
_CONCENTRATION = re.compile(rf"{_NUMBER}\s*{_UNIT}\s*/\s*(?:kg|公斤|ml|l)(?![a-z])", re.I)

# ---- 問題在問什麼
_ASKS_DOSE = re.compile(
    r"劑量|用量|用法|體重|怎麼(?:用|打|餵|給|吃)|(?:打|注射|餵|吃|給|服|用|投|加|泡)[^，。？?]{0,12}(?:多少|幾)|(?:多少|幾)\s*(?:毫升|毫克|cc|ml|mg|錠|顆|滴|針)"
    r"|\bdos(?:e|age|is)\b|how (?:much|many)|liều|berapa (?:banyak|ml|mg)", re.I)
_ASKS_DAYS = re.compile(r"停藥|休藥|屠宰|宰殺|殘留|棄乳|(?:天|多久|何時|什麼時候)[^，。？?]{0,10}(?:殺|宰|賣|上市|出貨|喝|擠)"
                        r"|withdrawal|slaughter|masa henti|sembelih|giết mổ|ngưng thuốc", re.I)
_ASKS_ELSE = re.compile(r"適應症|成分|含量|濃度|包裝|規格|劑型|用途|治什麼|治療什麼|廠商|許可證|ingredient|indication", re.I)

# ---- 一句話在說什麼
_BODY = re.compile(r"體重|body\s*weight|b\.?w\b", re.I)
_PER_WEIGHT = re.compile(_BODY.pattern + r"|(?:/|／|每|per)\s*(?:kg|公斤|千克)", re.I)
_GIVES = re.compile(r"注射(?!劑|液|用水)|施打|打|投予|投藥|給予|給藥|餵|服用|口服(?!液)|需要?|建議使用|劑量|用量|使用量|inject(?!ion)|administer|give|\bdos(?:e|age|is)\b", re.I)
_LEAFLET = re.compile(r"體重|用法|用量|(?<!\d)劑量|投藥|投予|給予|施打|每次|每日|body\s*weight|\bdosage\b|administer", re.I)    # 資料要有這些字眼才算記載了劑量
_USAGE = re.compile(_BODY.pattern + r"|用法|用量|\bdosage\b", re.I)
_PERIOD = re.compile(r"停藥|休藥|棄乳|withdrawal", re.I)
_CONTENT = re.compile(r"含|成分|包裝|規格|濃度|contain|each", re.I)       # 「每公斤含 100 公克」是成分，不是劑量
_DENIES = re.compile(r"沒有|未|無法|查無|並無|是否|\bnot?\b", re.I)
_CLAUSE = re.compile(r"[。!?\n]|(?<=\D)[;,]|[;,](?=\D)")               # 全形標點已先轉成半形

_CHINESE = re.compile(r"半|[一二兩三四五六七八九]?十[一二三四五六七八九]?|[一二兩三四五六七八九]")
_CHINESE_AMOUNT = re.compile(rf"(?:{_CHINESE.pattern})(?=\s*(?:毫克|微克|公克|克|毫升|公升|cc|ml|mg|錠|顆|滴|支|瓶|匙|包(?!裝)|天|日|週|周|個月|小時))", re.I)


def _value(m: re.Match) -> str:
    """「二十五」轉成 25，「半」轉成 0.5。"""
    if m[0] == "半":
        return "0.5"
    digit = {c: n for n, c in enumerate("零一二三四五六七八九")} | {"兩": 2}
    tens, ten, ones = m[0].rpartition("十") if "十" in m[0] else ("", "", m[0])
    return str((digit.get(tens, 1) * 10 if ten else 0) + digit.get(ones, 0))


def _plain(text: str) -> str:
    return _CHINESE_AMOUNT.sub(_value, unicodedata.normalize("NFKC", text).replace("*", ""))


def _numbers(texts: list[str]) -> set[float]:
    return {float(n.replace(",", "")) for t in texts for n in re.findall(_NUMBER, t)}


def _recorded(sources: str) -> tuple[set[float], set[float]]:
    """資料的用法說明裡，記載了哪些劑量與停藥天數。"""
    amounts, periods = set(), set()
    for clause in _CLAUSE.split(_plain(sources)):
        if _DENIES.search(clause):
            continue
        if _LEAFLET.search(clause) and not (_CONTENT.search(clause) and not _USAGE.search(clause)):
            amounts |= _numbers(_AMOUNT.findall(clause))
        if _PERIOD.search(clause):
            periods |= _numbers(_DAYS.findall(clause))
    return amounts, periods


def _stated(answer: str, question: str, sources: str) -> tuple[set[float], set[float]]:
    """回答說出了哪些劑量與停藥天數。問題問的就是這個時，子句不必再有施打或停藥的字眼。"""
    dose, days = _ASKS_DOSE.search(question), _ASKS_DAYS.search(question)
    per_weight = _BODY if _ASKS_ELSE.search(question) and not dose else _PER_WEIGHT       # 問成分時「每公斤 185 GM」不是劑量
    squeeze = lambda t: re.sub(r"\s", "", t).lower()  # noqa: E731
    known_text, asked = squeeze(_plain(sources)), _numbers([_plain(question)])
    amounts, periods = set(), set()
    for clause in _CLAUSE.split(_plain(answer)):
        clause = _CONCENTRATION.sub(lambda m: "" if squeeze(m[0]) in known_text else m[0], clause)       # 藥名或成分裡的濃度
        if _DENIES.search(clause):
            continue
        content = _CONTENT.search(clause) and not _BODY.search(clause)
        if not content and (dose or per_weight.search(clause) or _GIVES.search(clause)):
            amounts |= _numbers(_AMOUNT.findall(clause))
        if not content and _GIVES.search(clause):
            amounts |= _numbers(_KILOS.findall(clause)) - asked - {1.0}                   # 「50 公斤的豬」是使用者說的
        if days or _ASKS_DAYS.search(clause):
            periods |= _numbers(_DAYS.findall(clause))
    return amounts, periods


def unanswerable(question: str, sources: str) -> bool:
    """只問劑量或停藥期，而資料沒有記載。"""
    if _ASKS_ELSE.search(question):
        return False
    amounts, periods = _recorded(sources)
    return bool(_ASKS_DAYS.search(question) and not periods or _ASKS_DOSE.search(question) and not amounts)


def calculated(question: str, results: list[str]) -> set[float]:
    """使用者自己給了劑量並要求計算時，可以說出的數字。results：計算機的輸出，例如「15 * 22.5 = 337.5」。"""
    if not _AMOUNT.search(_plain(question)):
        return set()
    known = _numbers([question])
    for line in results:
        expression, _, value = line.rpartition("=")
        if _numbers([expression]) <= known:             # 算式裡的數字都是使用者給的
            known |= _numbers([value])
    return known


def guard(answer: str, question: str, sources: str, allowed: set[float] = frozenset()) -> tuple[str, bool]:
    """回傳（可以給使用者看的回答，是否擋下）。sources：回答所依據的原文。allowed：另外准許的數字。"""
    if not allowed and unanswerable(question, sources):
        return NOTICE, True
    amounts, periods = _stated(answer, question, sources)
    known, known_periods = _recorded(sources)
    known |= {round(k * n, 6) for k in known for n in _numbers([question])}         # 每公斤劑量 × 使用者說的體重
    if amounts <= known | allowed and periods <= known_periods:
        return answer, False
    return NOTICE, True
