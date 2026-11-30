"""Turn a chat message into a ride request.

This is the offline, rule-based reader used as a fallback (and for a demo without network).
An LLM reader can replace it behind the same `parse()` signature.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

WEEKDAYS = {"月": 0, "火": 1, "水": 2, "木": 3, "金": 4, "土": 5, "日": 6}
WEEKDAYS_EN = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5,
               "sunday": 6}
KANJI_NUM = {"十二": 12, "十一": 11, "十": 10, "九": 9, "八": 8, "七": 7, "六": 6, "五": 5, "四": 4,
             "三": 3, "二": 2, "一": 1}

# destination key -> (aliases, is_medical); specific names first. Keys match place keys in the scenarios.
DESTINATIONS = {
    "tomakomai_hosp": (["苫小牧市立病院", "苫小牧の市立病院", "苫小牧市立", "tomakomai city hospital"], True),
    "oji_hosp": (["王子総合病院", "王子病院", "oji general", "oji hospital"], True),
    "chitose_hosp": (["市立千歳市民病院", "千歳市民病院", "千歳の市民病院", "chitose city hospital",
                      "chitose hospital"], True),
    "clinic": (["渡邉医院", "渡辺医院", "わたなべ医院", "渡邉", "watanabe clinic"], True),
    "oiwake_clinic": (["あびら追分クリニック", "追分クリニック", "追分菊池病院", "菊池病院", "oiwake clinic"], True),
    "dentist": (["早来ファミリー歯科", "歯医者", "歯科", "dentist"], True),
    "townhall": (["安平町役場", "町役場", "役場", "town office", "town hall"], False),
    "super": (["フーズショップきしだ", "きしだ", "スーパー", "kishida", "supermarket"], False),
    "pharmacy": (["ふじい薬局", "薬局", "pharmacy"], False),
    "post": (["早来雪だるま郵便局", "郵便局", "post office"], False),
    "rapia": (["ラピア", "rapia"], False),
    "ibuki": (["い・ぶ・き", "いぶき", "ibuki"], False),
    "onsen": (["鶴の湯", "温泉", "onsen", "hot spring"], False),
}
RETURN_WORDS = ("帰り", "かえり", "送って帰", "take me home", "ride back", "ride home", "back home",
                "pick me up")
WHEELCHAIR_WORDS = ("車いす", "車椅子", "wheelchair")
PAIR_WORDS = ("2人", "二人", "夫婦", "妻と", "夫と", "two of us", "with my wife", "with my husband")


def at(h: int, m: int = 0) -> float:
    return 60.0 * h + m


MORNING = at(9), at(11, 30)
AFTERNOON = at(13), at(16)


@dataclass(frozen=True)
class Parsed:
    destination: str          # the facility; for a trip home it is where the pickup happens
    weekday: int | None
    earliest: float           # outbound: arrival window. return: pickup window
    latest: float
    party: int = 1
    appointment: float | None = None
    priority: float = 1.0     # unserved penalty multiplier: medical 1.0, errands 0.6
    kind: str = "outbound"    # "outbound" or "return"
    wheelchair: bool = False


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    for k, v in KANJI_NUM.items():          # 九時 -> 9時 (longest first)
        text = text.replace(f"{k}時", f"{v}時")
    return text


def _time(text: str) -> float | None:
    if m := re.search(r"(\d{1,2})\s*時\s*半", text):
        return at(int(m[1]), 30)
    if m := re.search(r"(\d{1,2})\s*時\s*(\d{1,2})\s*分", text):
        return at(int(m[1]), int(m[2]))
    if m := re.search(r"(\d{1,2}):(\d{2})", text):
        return at(int(m[1]), int(m[2]))
    if m := re.search(r"(\d{1,2})\s*時", text):
        return at(int(m[1]))
    if m := re.search(r"\b(?:at|around) (\d{1,2})(?:\s*(am|pm))?\b", text, re.I):
        h = int(m[1]) + (12 if (m[2] or "").lower() == "pm" and int(m[1]) < 12 else 0)
        return at(h)
    return None


def parse(text: str, places: dict[str, tuple[list[str], bool]] | None = None) -> Parsed | None:
    """None if no known destination is mentioned (Noriai then asks a follow-up question).
    `places` adds an area's own facilities: key -> (names, is_medical), checked first."""
    t = _normalise(text)
    low = t.lower()
    table = {**(places or {}), **DESTINATIONS}
    dest = next((k for k, (aliases, _) in table.items()
                 if any(_normalise(a).lower() in low for a in aliases)), None)
    if dest is None:
        return None
    medical = table[dest][1]
    weekday = next((d for k, d in WEEKDAYS.items() if f"{k}曜" in t), None)
    if weekday is None:
        weekday = next((d for k, d in WEEKDAYS_EN.items() if k in low), None)
    party = 2 if any(k in low for k in PAIR_WORDS) else 1
    wheelchair = any(k in low for k in WHEELCHAIR_WORDS)
    priority = 1.0 if medical else 0.6
    when = _time(t)
    if any(k in low for k in RETURN_WORDS):
        # Going home: be picked up within an hour of the time they mention (done at the clinic).
        start = when if when is not None else at(12)
        return Parsed(dest, weekday, start, start + 60, party, None, priority, "return", wheelchair)
    if when is not None:
        # Patients may arrive up to 60 min early (clinics take patients in order);
        # for other errands, 30 min. Always 10 / 5 min before the appointment.
        earliest = when - (60 if medical else 30)
        latest = when - (10 if medical else 5)
    elif "午後" in t or "afternoon" in low:
        earliest, latest = AFTERNOON
    else:
        earliest, latest = MORNING
    return Parsed(dest, weekday, earliest, latest, party, when, priority, "outbound", wheelchair)
