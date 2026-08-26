"""UI / AI language preference helpers. Does not change stored domain values."""

from typing import Literal

UiLanguage = Literal["zh", "en"]


def normalize_ui_language(value: str | None) -> UiLanguage:
    raw = (value or "").strip().lower()
    if raw.startswith("en"):
        return "en"
    return "zh"


def ai_output_language_instruction(language: UiLanguage) -> str:
    if language == "en":
        return (
            "Output language: English. Write generated explanations, reasons, "
            "normalized current_value statements, solution_objective, component names, "
            "descriptions, why_recommended, unresolved_note, and answers in English. "
            "Do not translate source_text, meeting transcript quotations, or company "
            "document excerpts; copy those fields exactly as supplied."
        )
    return (
        "输出语言：简体中文。所有生成的说明、判断理由、规范化后的 current_value、"
        "方案目标、组件名称与描述、推荐理由、未解决问题说明以及回答均使用简体中文。"
        "不要翻译 source_text、会议原文摘录或公司文档摘录；这些字段必须原样复制。"
    )
