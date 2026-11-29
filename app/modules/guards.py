from __future__ import annotations

import re
from dataclasses import dataclass, field

MEDICAL_REFUSAL = "জরুরি বা চিকিৎসা সংক্রান্ত পরামর্শের জন্য আমি আপনাকে আমাদের ডাক্তারের সাথে সংযুক্ত করছি।"
HUMAN_ESCALATION = "আপনার কলটি মানব সহায়তা টিমের কাছে স্থানান্তরের জন্য চিহ্নিত করা হয়েছে।"


@dataclass
class GuardResult:
    text: str
    transfer_requested: bool = False
    events: list[str] = field(default_factory=list)


class FactualConsistencyGuard:
    def apply(self, text: str, facts: dict[str, str]) -> GuardResult:
        changed = text
        events = []
        for field, value in facts.items():
            if field in {"doctor", "fee", "date", "time", "serial"} and field in text.lower() and str(value).lower() not in text.lower():
                changed = re.sub(rf"(?i)\b{re.escape(field)}\b\s*[:=-]?\s*[^,.!?;]+", f"{field}: {value}", changed)
                events.append(f"factual_mismatch:{field}")
        return GuardResult(changed, events=events)


class MedicalAdviceGuard:
    _PATTERN = re.compile(r"\b(take|กิน|খান|খাও|prescribe|diagnos|ওষুধ|medicine|dose|ডোজ)\b", re.I)

    def apply(self, text: str) -> GuardResult:
        if self._PATTERN.search(text):
            return GuardResult(MEDICAL_REFUSAL, transfer_requested=True, events=["medical_advice_refusal"])
        return GuardResult(text)


class HumanEscalationGuard:
    """Flag explicit human requests and urgent/complex calls for handoff."""

    _PATTERN = re.compile(
        r"\b(agent|human|operator|representative|emergency|urgent|হিউম্যান|মানুষ|মানব|অপারেটর|কর্মকর্তা|জরুরি|ইমার্জেন্সি)\b"
        r"|ডাক্তারের সাথে কথা|মানুষের সাথে কথা|বুঝতে পারছেন না",
        re.I,
    )

    def apply(self, text: str) -> GuardResult:
        if self._PATTERN.search(text):
            return GuardResult(HUMAN_ESCALATION, transfer_requested=True, events=["human_escalation_requested"])
        return GuardResult(text)


def sanitize_output(text: str, max_chars: int) -> str:
    clean = re.sub(r"[`*_#<>]|https?://\S+|[\U0001F300-\U0001FAFF]", "", text)
    return " ".join(clean.split())[:max_chars]
