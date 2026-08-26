"""Deterministic PDF Solution Brief from persisted approved-solution state.

No LLM calls. Evidence excerpts come from live DocumentChunk rows only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from urllib.parse import quote
from xml.sax.saxutils import escape

from fastapi import HTTPException
from reportlab.lib.colors import Color, HexColor, white
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from approved_solutions import (
    build_approved_solution_response,
    current_approved_solution,
)
from locale_util import normalize_ui_language
from capability_matching import build_capability_matches_response
from requirement_roles import is_context_category
from models import (
    ApprovedSolutionComponentEvidence,
    CompanyDocument,
    Customer,
    DocumentChunk,
    Requirement,
)
from schemas import (
    ApprovedSolutionResponse,
    CapabilityMatchesResponse,
    CapabilityStatus,
    GroundingType,
    RequirementStatus,
)

ACCENT = HexColor("#3c3a72")
ACCENT_SOFT = HexColor("#ecebf6")
TEXT = HexColor("#171717")
MUTED = HexColor("#6f6d68")
FAINT = HexColor("#9a9892")
BORDER = HexColor("#e6e3dc")
SURFACE = HexColor("#faf9f6")
WARNING = HexColor("#a67c2d")
WARNING_BG = HexColor("#f7f1e4")
DANGER = HexColor("#9b3c3c")
SUCCESS = HexColor("#2f6b4f")
PAGE_BG = HexColor("#f4f3ef")

P0_CATEGORIES = [
    "Business Problem",
    "Business Goal",
    "Current Environment",
    "Technical Requirement",
    "Deployment",
    "Data / Privacy",
]

CATEGORY_LABELS = {
    "Business Problem": "业务问题",
    "Business Goal": "业务目标",
    "Current Environment": "当前环境",
    "Technical Requirement": "技术要求",
    "Deployment": "部署",
    "Data / Privacy": "数据 / 隐私",
}

GROUNDING_LABELS = {
    GroundingType.grounded.value: "有公司依据",
    GroundingType.partially_grounded.value: "部分依据",
    GroundingType.validation_required.value: "待验证能力",
    GroundingType.capability_gap.value: "能力缺口",
}

CAPABILITY_LABELS = {
    CapabilityStatus.supported.value: "已支持",
    CapabilityStatus.partially_supported.value: "部分支持",
    CapabilityStatus.gap.value: "能力缺口",
    CapabilityStatus.unverified.value: "未验证",
}

STATUS_LABELS = {
    RequirementStatus.confirmed.value: "已确认",
    RequirementStatus.uncertain.value: "不确定",
    RequirementStatus.missing.value: "缺失",
    RequirementStatus.conflict.value: "冲突",
}

STATUS_LABELS_EN = {
    RequirementStatus.confirmed.value: "Confirmed",
    RequirementStatus.uncertain.value: "Uncertain",
    RequirementStatus.missing.value: "Missing",
    RequirementStatus.conflict.value: "Conflict",
}

GROUNDING_LABELS_EN = {
    GroundingType.grounded.value: "Grounded",
    GroundingType.partially_grounded.value: "Partially Grounded",
    GroundingType.validation_required.value: "Validation Required",
    GroundingType.capability_gap.value: "Capability Gap",
}

CAPABILITY_LABELS_EN = {
    CapabilityStatus.supported.value: "Supported",
    CapabilityStatus.partially_supported.value: "Partially Supported",
    CapabilityStatus.gap.value: "Capability Gap",
    CapabilityStatus.unverified.value: "Unverified",
}

RISK_CAPABILITY_STATUSES = {
    CapabilityStatus.partially_supported.value,
    CapabilityStatus.unverified.value,
    CapabilityStatus.gap.value,
}

RISK_GROUNDING = {
    GroundingType.partially_grounded.value,
    GroundingType.validation_required.value,
    GroundingType.capability_gap.value,
}

FONT_NAME = "STSong-Light"
_FONTS_READY = False


def _register_fonts() -> None:
    global _FONTS_READY, FONT_NAME
    if _FONTS_READY:
        return
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    FONT_NAME = "STSong-Light"
    _FONTS_READY = True


def brief_labels(language: str) -> dict[str, str]:
    if language == "en":
        return {
            "title": "Customer Solution Brief",
            "customer": "Customer",
            "industry": "Industry",
            "generated": "Generated",
            "solution_status": "Solution status",
            "approved": "Approved",
            "needs_review": "Needs Review",
            "exec": "Executive Summary",
            "context": "Customer Context",
            "confirmed": "Confirmed Requirements",
            "solution": "Approved Solution",
            "coverage": "Requirement Coverage",
            "evidence": "Company Evidence",
            "risks": "Risks / Validation Items",
            "next": "Recommended Next Step",
            "objective": "Solution objective",
            "why": "Why recommended",
            "covered_reqs": "Requirements addressed",
            "unresolved": "Validation / gap note (not a confirmed capability)",
            "problem": "Business Problem",
            "goal": "Business Goal",
            "generated_by": "Generated by SolutionPilot",
            "page": "Page {n}",
            "page_inline": "Page {n}",
            "no_evidence": "No live company-document excerpts are available for the approved components.",
            "evidence_note": "Excerpts are copied from live company documents and are not rewritten or translated.",
            "no_risks": "No blocking capability gaps or validation items are currently recorded.",
            "footer_note": "Generated by SolutionPilot from approved structured data. This is not an AI-regenerated solution.",
            "header_right": "{customer} · Customer Solution Brief",
            "rematch": "Capability matching needs update (missing or stale matches are not treated as supported).",
            "summary": "Confirmed requirements: {confirmed}. Capability matching (technical / deployment / data-privacy only): supported {supported}, partially supported {partial}, gap {gap}, unverified {unverified}. Approved components: {components}. Status: {status}.",
            "not_covered": "Not covered (capability requirement not mapped to a component)",
            "not_addressed": "Not explicitly addressed by the solution",
            "via_objective": "Addressed through the solution objective",
            "traces_unknown": "Older approved solution has no requirement-response traces",
            "cap_unavailable": "Capability match unavailable / rematch required",
            "context_role": "Customer context (not capability-matched)",
            "stale_evidence": "The originally cited company-document evidence is no longer available. This export does not keep stale excerpts.",
            "no_linked": "Not linked to a current requirement",
            "stale_docs": "Company-document evidence is stale or deleted. This export is the approved snapshot and is not validated against current company documents.",
            "stale_reqs": "Customer requirements changed after approval. This export is not a re-reviewed solution.",
            "validation_note": "Rendered as validation required or capability gap, not as a confirmed company capability.",
        }
    return {
        "title": "客户解决方案简报",
        "customer": "客户",
        "industry": "行业",
        "generated": "生成时间",
        "solution_status": "方案状态",
        "approved": "已批准",
        "needs_review": "需要重新审核",
        "exec": "执行摘要",
        "context": "客户背景",
        "confirmed": "已确认需求",
        "solution": "解决方案",
        "coverage": "需求覆盖",
        "evidence": "公司依据",
        "risks": "风险 / 待验证项",
        "next": "建议下一步",
        "objective": "解决方案目标",
        "why": "为什么推荐",
        "covered_reqs": "覆盖需求",
        "unresolved": "待验证 / 缺口说明（非已证实能力）",
        "problem": "业务问题",
        "goal": "业务目标",
        "generated_by": "由 SolutionPilot 生成",
        "page": "第 {n} 页",
        "page_inline": "第 {n} 页",
        "no_evidence": "当前已批准方案组件没有可出示的有效公司文档摘录。",
        "evidence_note": "摘录取自当前仍存在的公司文档原文，未经改写或翻译。",
        "no_risks": "当前没有记录阻塞性能力缺口或待验证项。",
        "footer_note": "本文件由 SolutionPilot 根据已批准的结构化数据生成，不是 AI 重新生成的方案。",
        "header_right": "{customer} · 客户解决方案简报",
        "rematch": "能力匹配需更新（未将过期/缺失匹配计为已支持）",
        "summary": "已确认需求 {confirmed} 项。能力匹配（仅技术 / 部署 / 数据隐私）：已支持 {supported}，部分支持 {partial}，能力缺口 {gap}，未验证 {unverified}。已批准方案组件 {components} 个。方案状态：{status}。",
        "not_covered": "未覆盖（能力需求未映射到组件）",
        "not_addressed": "方案未明确响应",
        "via_objective": "通过解决方案目标响应",
        "traces_unknown": "较旧批准方案未记录需求响应追踪",
        "cap_unavailable": "能力匹配不可用 / 需重新匹配",
        "context_role": "客户背景（不参与能力匹配）",
        "stale_evidence": "原引用的公司文档证据已失效或已被删除，本文件不保留失效摘录。",
        "no_linked": "未关联当前需求",
        "stale_docs": "公司资料证据已失效或被删除。本文件导出的是当前已批准方案快照，不能视为经最新公司资料验证的方案。",
        "stale_reqs": "客户需求在方案批准后发生了变化。本文件不能视为当前已重新审核的方案。",
        "validation_note": "以下不将该组件表述为已证实的公司能力。",
    }


@dataclass
class BriefEvidence:
    document_id: int
    document_filename: str
    page_number: int | None
    excerpt: str


@dataclass
class BriefComponent:
    name: str
    description: str
    why_recommended: str
    grounding_type: str
    unresolved_note: str | None
    requirement_labels: list[str]
    evidence: list[BriefEvidence]
    missing_live_evidence: bool


@dataclass
class BriefRequirement:
    id: int
    category: str
    current_value: str
    status: str
    capability_status: str | None
    coverage_components: list[str]
    addressed_via: str | None


@dataclass
class SolutionBriefData:
    customer_name: str
    industry: str
    background: str
    generated_at: datetime
    solution_status: str
    needs_review: bool
    grounding_stale: bool
    solution_objective: str
    confirmed_count: int
    capability_supported: int
    capability_partial: int
    capability_gap: int
    capability_unverified: int
    rematch_needed: bool
    business_problem: str
    business_goal: str
    requirements: list[BriefRequirement]
    components: list[BriefComponent]
    next_action: str
    next_action_reason: str
    stale_explanation: str
    language: str
    labels: dict[str, str]
    traces_recorded: bool


def sanitize_customer_filename(name: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", (name or "").strip(), flags=re.UNICODE)
    cleaned = re.sub(r"_+", "_", cleaned).strip("._")
    return cleaned or "Customer"


def solution_brief_filename(customer_name: str) -> str:
    return f"SolutionPilot_{sanitize_customer_filename(customer_name)}_Solution_Brief.pdf"


def content_disposition(filename: str) -> str:
    ascii_name = filename.encode("ascii", "ignore").decode("ascii") or "SolutionPilot_Solution_Brief.pdf"
    ascii_name = ascii_name.replace('"', "")
    return (
        f'attachment; filename="{ascii_name}"; '
        f"filename*=UTF-8''{quote(filename)}"
    )


def _styles() -> dict[str, ParagraphStyle]:
    _register_fonts()
    base = dict(fontName=FONT_NAME, wordWrap="CJK")

    def style(name: str, **kwargs) -> ParagraphStyle:
        return ParagraphStyle(name, **base, **kwargs)

    return {
        "brand": style("brand", fontSize=11, textColor=ACCENT, leading=14),
        "kicker": style("kicker", fontSize=9, textColor=FAINT, leading=12),
        "cover_title": style("cover_title", fontSize=22, leading=28, textColor=TEXT),
        "meta_label": style("meta_label", fontSize=8, textColor=FAINT, leading=11),
        "meta_value": style("meta_value", fontSize=11, leading=15, textColor=TEXT),
        "h1": style(
            "h1", fontSize=13, leading=18, textColor=ACCENT, spaceBefore=4, spaceAfter=6
        ),
        "body": style("body", fontSize=10, leading=15, textColor=TEXT),
        "muted": style("muted", fontSize=9, leading=13, textColor=MUTED),
        "small": style("small", fontSize=8.5, leading=12, textColor=MUTED),
        "card_title": style("card_title", fontSize=11, leading=15, textColor=TEXT),
        "label": style("label", fontSize=8, leading=11, textColor=FAINT),
        "excerpt": style("excerpt", fontSize=9, leading=13, textColor=TEXT, leftIndent=8),
        "warning": style("warning", fontSize=10, leading=14, textColor=WARNING),
        "footer": style("footer", fontSize=8, leading=10, textColor=FAINT),
        "footer_right": style(
            "footer_right", fontSize=8, leading=10, textColor=FAINT, alignment=TA_RIGHT
        ),
        "header_left": style(
            "header_left", fontSize=8, leading=10, textColor=ACCENT, alignment=TA_LEFT
        ),
        "header_right": style(
            "header_right", fontSize=8, leading=10, textColor=MUTED, alignment=TA_RIGHT
        ),
    }


def _pack(data: SolutionBriefData, zh_map: dict[str, str], en_map: dict[str, str], value: str) -> str:
    pack = en_map if data.language == "en" else zh_map
    return pack.get(value, value)


def _status_req_label(data: SolutionBriefData, status: str) -> str:
    return _pack(data, STATUS_LABELS, STATUS_LABELS_EN, status)


def _grounding_label(data: SolutionBriefData, value: str) -> str:
    return _pack(data, GROUNDING_LABELS, GROUNDING_LABELS_EN, value)


def _cap_label(data: SolutionBriefData, requirement: BriefRequirement) -> str:
    if is_context_category(requirement.category):
        return data.labels["context_role"]
    if not requirement.capability_status:
        return data.labels["cap_unavailable"]
    return _pack(data, CAPABILITY_LABELS, CAPABILITY_LABELS_EN, requirement.capability_status)


def _requirement_coverage_text(
    data: SolutionBriefData, requirement: BriefRequirement
) -> str:
    if requirement.coverage_components:
        return " → ".join(requirement.coverage_components)
    if requirement.addressed_via == "objective":
        return data.labels["via_objective"]
    if data.traces_recorded:
        return data.labels["not_addressed"]
    if is_context_category(requirement.category):
        return data.labels["traces_unknown"]
    return data.labels["not_covered"]


def _p(text: str | None, style: ParagraphStyle, fallback: str = "—") -> Paragraph:
    value = (text or "").strip() or fallback
    return Paragraph(escape(value).replace("\n", "<br/>"), style)


def _category_label(category: str, language: str = "zh") -> str:
    if language == "en":
        return category
    zh = CATEGORY_LABELS.get(category)
    if zh:
        return f"{zh}"
    return category


def _first_confirmed(requirements: list[Requirement], category: str) -> str:
    for requirement in requirements:
        if (
            requirement.category == category
            and requirement.status == RequirementStatus.confirmed.value
            and (requirement.current_value or "").strip()
        ):
            return requirement.current_value.strip()
    return ""


def _dedupe_evidence(items: list[BriefEvidence]) -> list[BriefEvidence]:
    seen: set[tuple[int, int | None, str]] = set()
    unique: list[BriefEvidence] = []
    for item in items:
        key = (item.document_id, item.page_number, item.excerpt.strip())
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def _live_evidence_for_component(db: Session, component_id: int) -> tuple[list[BriefEvidence], bool]:
    rows = (
        db.query(ApprovedSolutionComponentEvidence)
        .filter(ApprovedSolutionComponentEvidence.component_id == component_id)
        .order_by(ApprovedSolutionComponentEvidence.id.asc())
        .all()
    )
    live: list[BriefEvidence] = []
    missing = False
    for row in rows:
        chunk = db.query(DocumentChunk).filter(DocumentChunk.id == row.chunk_id).first()
        document = (
            db.query(CompanyDocument).filter(CompanyDocument.id == row.document_id).first()
        )
        if chunk is None or document is None:
            missing = True
            continue
        live.append(
            BriefEvidence(
                document_id=document.id,
                document_filename=document.original_filename,
                page_number=chunk.page_number,
                excerpt=chunk.text,
            )
        )
    if rows and not live:
        missing = True
    return _dedupe_evidence(live), missing


def assemble_solution_brief(
    db: Session, customer_id: int, language: str = "zh"
) -> SolutionBriefData:
    from main import build_next_action, load_readiness

    lang = normalize_ui_language(language)
    copy = brief_labels(lang)

    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    solution = current_approved_solution(db, customer_id)
    if solution is None:
        raise HTTPException(
            status_code=409,
            detail="请先生成并批准解决方案，再导出方案文档。",
        )

    approved: ApprovedSolutionResponse = build_approved_solution_response(
        db, solution, persist_status=True
    )
    requirements = (
        db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .order_by(Requirement.id.asc())
        .all()
    )
    confirmed = [
        requirement
        for requirement in requirements
        if requirement.status == RequirementStatus.confirmed.value
    ]
    matches: CapabilityMatchesResponse = build_capability_matches_response(db, customer_id)
    match_by_id = {item.requirement_id: item for item in matches.matches}

    req_by_id = {requirement.id: requirement for requirement in requirements}
    coverage: dict[int, list[str]] = {requirement.id: [] for requirement in confirmed}
    components: list[BriefComponent] = []
    for component in approved.components:
        req_labels: list[str] = []
        for requirement_id in component.requirement_ids:
            requirement = req_by_id.get(requirement_id)
            if requirement is None:
                continue
            label = (requirement.current_value or "").strip() or _category_label(requirement.category, lang)
            req_labels.append(label)
            if requirement.id in coverage and component.name not in coverage[requirement.id]:
                coverage[requirement.id].append(component.name)
        live, missing = _live_evidence_for_component(db, component.id)
        grounding_value = (
            component.grounding_type.value
            if hasattr(component.grounding_type, "value")
            else str(component.grounding_type)
        )
        show_evidence = grounding_value not in {
            GroundingType.validation_required.value,
            GroundingType.capability_gap.value,
        }
        match_evidence: list[BriefEvidence] = []
        if show_evidence:
            for requirement_id in component.requirement_ids:
                match = match_by_id.get(requirement_id)
                if match is None:
                    continue
                if match.status not in {
                    CapabilityStatus.supported,
                    CapabilityStatus.partially_supported,
                }:
                    continue
                for item in match.evidence:
                    match_evidence.append(
                        BriefEvidence(
                            document_id=item.document_id,
                            document_filename=item.document_filename,
                            page_number=item.page_number,
                            excerpt=item.excerpt,
                        )
                    )
        merged = _dedupe_evidence([*live, *match_evidence]) if show_evidence else []
        components.append(
            BriefComponent(
                name=component.name,
                description=component.description,
                why_recommended=component.why_recommended,
                grounding_type=grounding_value,
                unresolved_note=component.unresolved_note,
                requirement_labels=req_labels,
                evidence=merged,
                missing_live_evidence=missing and bool(approved.grounding_stale),
            )
        )

    brief_requirements: list[BriefRequirement] = []
    traces_recorded = bool(approved.traces_recorded)
    via_by_id = {
        trace.requirement_id: (
            trace.via.value if hasattr(trace.via, "value") else str(trace.via)
        )
        for trace in approved.requirement_traces
    }
    for requirement in confirmed:
        match = match_by_id.get(requirement.id)
        brief_requirements.append(
            BriefRequirement(
                id=requirement.id,
                category=requirement.category,
                current_value=(requirement.current_value or "").strip() or "—",
                status=requirement.status,
                capability_status=match.status.value if match else None,
                coverage_components=coverage.get(requirement.id, []),
                addressed_via=via_by_id.get(requirement.id),
            )
        )

    readiness = load_readiness(customer_id, db)
    next_action = build_next_action(readiness, lang)
    needs_review = approved.status.value == "needs_review" or bool(approved.grounding_stale)
    if approved.grounding_stale:
        stale_explanation = copy["stale_docs"]
    elif approved.status.value == "needs_review":
        stale_explanation = copy["stale_reqs"]
    else:
        stale_explanation = ""

    return SolutionBriefData(
        customer_name=customer.name,
        industry=(customer.industry or "").strip() or "—",
        background=(customer.background or "").strip(),
        generated_at=datetime.now(),
        solution_status=approved.status.value,
        needs_review=needs_review,
        grounding_stale=bool(approved.grounding_stale),
        solution_objective=approved.solution_objective,
        confirmed_count=len(confirmed),
        capability_supported=matches.summary.supported,
        capability_partial=matches.summary.partially_supported,
        capability_gap=matches.summary.gap,
        capability_unverified=matches.summary.unverified,
        rematch_needed=matches.rematch_needed,
        business_problem=_first_confirmed(confirmed, "Business Problem"),
        business_goal=_first_confirmed(confirmed, "Business Goal"),
        requirements=brief_requirements,
        components=components,
        next_action=next_action.recommended_action,
        next_action_reason=next_action.reason,
        stale_explanation=stale_explanation,
        language=lang,
        labels=copy,
        traces_recorded=traces_recorded,
    )


def _header_footer(canvas, doc, data: SolutionBriefData) -> None:
    styles = _styles()
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(PAGE_BG)
    canvas.rect(0, 0, width, height, fill=1, stroke=0)
    canvas.setFillColor(white)
    canvas.rect(14 * mm, 14 * mm, width - 28 * mm, height - 28 * mm, fill=1, stroke=0)
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.4)
    canvas.rect(14 * mm, 14 * mm, width - 28 * mm, height - 28 * mm, fill=0, stroke=1)

    header = Table(
        [
            [
                _p("SolutionPilot", styles["header_left"]),
                _p(
                    data.labels["header_right"].replace("{customer}", data.customer_name),
                    styles["header_right"],
                ),
            ]
        ],
        colWidths=[90 * mm, 86 * mm],
    )
    header.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    header.wrapOn(canvas, 176 * mm, 12 * mm)
    header.drawOn(canvas, 17 * mm, height - 22 * mm)
    canvas.setStrokeColor(ACCENT)
    canvas.setLineWidth(1.2)
    canvas.line(17 * mm, height - 23.5 * mm, width - 17 * mm, height - 23.5 * mm)

    footer = Table(
        [
            [
                _p(data.labels["generated_by"], styles["footer"]),
                _p(data.labels["page"].replace("{n}", str(doc.page)), styles["footer_right"]),
            ]
        ],
        colWidths=[90 * mm, 86 * mm],
    )
    footer.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    footer.wrapOn(canvas, 176 * mm, 10 * mm)
    footer.drawOn(canvas, 17 * mm, 16 * mm)
    canvas.restoreState()


def _card(inner, styles, tint: Color | None = None) -> Table:
    table = Table([[inner]], colWidths=[176 * mm])
    table.splitByRow = 1
    bg = tint or SURFACE
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def _section(title: str, styles) -> list:
    bar = Table(
        [[_p(title, styles["h1"])]],
        colWidths=[176 * mm],
    )
    bar.setStyle(
        TableStyle(
            [
                ("LINEBEFORE", (0, 0), (0, 0), 3, ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    return [Spacer(1, 8), bar, Spacer(1, 4)]


def _status_line(data: SolutionBriefData) -> str:
    if data.needs_review:
        return data.labels["needs_review"]
    return data.labels["approved"]


def _build_risks(data: SolutionBriefData, styles) -> list:
    items: list[str] = []
    if data.needs_review:
        items.append(data.stale_explanation)
    if data.rematch_needed:
        items.append(data.labels["rematch"])
    for requirement in data.requirements:
        status = requirement.capability_status
        if status in RISK_CAPABILITY_STATUSES:
            items.append(
                f"{_cap_label(data, requirement)}: {requirement.current_value}"
            )
        if not requirement.coverage_components:
            if requirement.addressed_via == "objective":
                continue
            if data.traces_recorded:
                items.append(
                    f"{data.labels['not_addressed']}: {requirement.current_value}"
                )
            elif is_context_category(requirement.category):
                continue
            else:
                items.append(
                    f"{data.labels['not_covered']}: {requirement.current_value}"
                )
    for component in data.components:
        if component.grounding_type in RISK_GROUNDING:
            note = (component.unresolved_note or "").strip()
            label = _grounding_label(data, component.grounding_type)
            prefix = f"{label} — "
            if component.name.startswith(prefix) or component.name.startswith(f"{label} "):
                heading = component.name
            else:
                heading = f"{prefix}{component.name}"
            if note:
                items.append(f"{heading}: {note}")
            else:
                items.append(heading)
        if component.missing_live_evidence:
            items.append(
                f"{component.name}: {data.labels['stale_docs']}"
            )
    if not items:
        return [
            _p(
                data.labels["no_risks"],
                styles["body"],
            )
        ]
    flow = []
    for item in items:
        flow.append(_p(f"• {item}", styles["body"]))
        flow.append(Spacer(1, 3))
    return flow


def _requirement_groups(data: SolutionBriefData) -> list[tuple[str, list[BriefRequirement]]]:
    grouped: dict[str, list[BriefRequirement]] = {}
    for requirement in data.requirements:
        grouped.setdefault(requirement.category, []).append(requirement)
    ordered: list[tuple[str, list[BriefRequirement]]] = []
    seen: set[str] = set()
    for category in P0_CATEGORIES:
        if category in grouped:
            ordered.append((category, grouped[category]))
            seen.add(category)
    for category, items in grouped.items():
        if category not in seen:
            ordered.append((category, items))
    return ordered


def build_story(data: SolutionBriefData) -> list:
    styles = _styles()
    story: list = []

    story.append(_p("SOLUTIONPILOT", styles["brand"]))
    story.append(_p(data.labels["title"], styles["cover_title"]))
    story.append(Spacer(1, 8))

    meta_rows = [
        [_p(data.labels["customer"], styles["meta_label"]), _p(data.customer_name, styles["meta_value"])],
        [_p(data.labels["industry"], styles["meta_label"]), _p(data.industry, styles["meta_value"])],
        [
            _p(data.labels["generated"], styles["meta_label"]),
            _p(data.generated_at.strftime("%Y-%m-%d %H:%M"), styles["meta_value"]),
        ],
        [
            _p(data.labels["solution_status"], styles["meta_label"]),
            _p(_status_line(data), styles["meta_value"]),
        ],
    ]
    meta = Table(meta_rows, colWidths=[48 * mm, 128 * mm])
    meta.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("LINEBELOW", (0, 0), (-1, -2), 0.3, BORDER),
            ]
        )
    )
    story.append(meta)
    story.append(Spacer(1, 8))

    if data.needs_review:
        banner_inner = [
            _p(data.labels["needs_review"], styles["warning"]),
            Spacer(1, 3),
            _p(data.stale_explanation, styles["body"]),
        ]
        stacked = Table([[item] for item in banner_inner], colWidths=[166 * mm])
        stacked.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        story.append(_card(stacked, styles, WARNING_BG))

    story.extend(_section(data.labels["exec"], styles))
    story.append(_p(data.solution_objective, styles["body"]))
    story.append(Spacer(1, 6))
    summary = data.labels["summary"].format(
        confirmed=data.confirmed_count,
        supported=data.capability_supported,
        partial=data.capability_partial,
        gap=data.capability_gap,
        unverified=data.capability_unverified,
        components=len(data.components),
        status=_status_line(data),
    )
    if data.rematch_needed:
        summary = summary + " " + data.labels["rematch"]
    story.append(_p(summary, styles["muted"]))

    story.extend(_section(data.labels["context"], styles))
    story.append(_p(f"{data.labels['customer']}: {data.customer_name}", styles["body"]))
    story.append(_p(f"{data.labels['industry']}: {data.industry}", styles["body"]))
    if data.background:
        story.append(Spacer(1, 3))
        story.append(_p(data.background, styles["body"]))
    if data.business_problem:
        story.append(Spacer(1, 4))
        story.append(_p(data.labels["problem"], styles["label"]))
        story.append(_p(data.business_problem, styles["body"]))
    if data.business_goal:
        story.append(Spacer(1, 4))
        story.append(_p(data.labels["goal"], styles["label"]))
        story.append(_p(data.business_goal, styles["body"]))

    story.extend(_section(data.labels["confirmed"], styles))
    for category, items in _requirement_groups(data):
        story.append(_p(_category_label(category, data.language), styles["label"]))
        for requirement in items:
            block = Table(
                [
                    [_p(requirement.current_value, styles["body"])],
                    [_p(_status_req_label(data, requirement.status), styles["small"])],
                ],
                colWidths=[166 * mm],
            )
            block.setStyle(
                TableStyle(
                    [
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 1),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ]
                )
            )
            story.append(_card(block, styles))
            story.append(Spacer(1, 5))

    story.extend(_section(data.labels["solution"], styles))
    story.append(_p(data.labels["objective"], styles["label"]))
    story.append(_p(data.solution_objective, styles["body"]))
    story.append(Spacer(1, 6))
    for component in data.components:
        grounding = _grounding_label(data, component.grounding_type)
        rows = [
            [_p(component.name, styles["card_title"])],
            [_p(grounding, styles["small"])],
            [_p(component.description, styles["body"])],
            [_p(data.labels["why"], styles["label"])],
            [_p(component.why_recommended, styles["body"])],
            [_p(data.labels["covered_reqs"], styles["label"])],
            [
                _p(
                    "；".join(component.requirement_labels) or data.labels["no_linked"],
                    styles["body"],
                )
            ],
        ]
        if component.unresolved_note and component.grounding_type in RISK_GROUNDING:
            rows.append([_p(data.labels["unresolved"], styles["label"])])
            rows.append([_p(component.unresolved_note, styles["body"])])
        inner = Table(rows, colWidths=[166 * mm])
        inner.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        tint = WARNING_BG if component.grounding_type in RISK_GROUNDING else SURFACE
        story.append(_card(inner, styles, tint))
        story.append(Spacer(1, 6))

    story.extend(_section(data.labels["coverage"], styles))
    for requirement in data.requirements:
        cap = _cap_label(data, requirement)
        comps = _requirement_coverage_text(data, requirement)
        line = f"{requirement.current_value}\n{cap}\n→ {comps}"
        story.append(_card(_p(line, styles["body"]), styles))
        story.append(Spacer(1, 5))

    story.extend(_section(data.labels["evidence"], styles))
    story.append(
        _p(
            data.labels["evidence_note"],
            styles["muted"],
        )
    )
    story.append(Spacer(1, 6))
    any_evidence = False
    seen_global: set[tuple[int, int | None, str]] = set()
    for component in data.components:
        if component.grounding_type in {
            GroundingType.validation_required.value,
            GroundingType.capability_gap.value,
        }:
            story.append(_p(component.name, styles["card_title"]))
            story.append(
                _p(
                    _grounding_label(data, component.grounding_type)
                    + ". "
                    + data.labels["validation_note"],
                    styles["body"],
                )
            )
            if component.unresolved_note:
                story.append(_p(component.unresolved_note, styles["muted"]))
            story.append(Spacer(1, 6))
            continue
        if component.missing_live_evidence and not component.evidence:
            story.append(_p(component.name, styles["card_title"]))
            story.append(
                _p(
                    data.labels["stale_evidence"],
                    styles["body"],
                )
            )
            story.append(Spacer(1, 6))
            continue
        if not component.evidence:
            continue
        story.append(_p(component.name, styles["card_title"]))
        for item in component.evidence:
            key = (item.document_id, item.page_number, item.excerpt.strip())
            if key in seen_global:
                continue
            seen_global.add(key)
            any_evidence = True
            page = (
                f" · {data.labels['page_inline'].replace('{n}', str(item.page_number))}"
                if item.page_number is not None
                else ""
            )
            caption = f"{item.document_filename}{page}"
            block = Table(
                [
                    [_p(caption, styles["label"])],
                    [_p(item.excerpt, styles["excerpt"])],
                ],
                colWidths=[166 * mm],
            )
            block.setStyle(
                TableStyle(
                    [
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 2),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ]
                )
            )
            story.append(_card(block, styles, ACCENT_SOFT))
            story.append(Spacer(1, 5))
    if not any_evidence and not any(
        c.grounding_type
        in {GroundingType.validation_required.value, GroundingType.capability_gap.value}
        or c.missing_live_evidence
        for c in data.components
    ):
        story.append(_p(data.labels["no_evidence"], styles["body"]))

    story.extend(_section(data.labels["risks"], styles))
    story.extend(_build_risks(data, styles))

    story.extend(_section(data.labels["next"], styles))
    story.append(_p(data.next_action, styles["body"]))
    if data.next_action_reason:
        story.append(_p(data.next_action_reason, styles["muted"]))

    story.append(Spacer(1, 16))
    story.append(
        HRFlowable(width="100%", thickness=0.4, color=BORDER, spaceBefore=4, spaceAfter=6)
    )
    story.append(
        _p(
            data.labels["footer_note"],
            styles["small"],
        )
    )
    return story


def render_solution_brief_pdf(data: SolutionBriefData) -> bytes:
    _register_fonts()
    buffer = BytesIO()
    doc = BaseDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=17 * mm,
        rightMargin=17 * mm,
        topMargin=28 * mm,
        bottomMargin=24 * mm,
        title=f"{data.customer_name} Customer Solution Brief",
        author="SolutionPilot",
    )
    frame = Frame(
        doc.leftMargin,
        doc.bottomMargin,
        doc.width,
        doc.height,
        id="body",
        showBoundary=0,
    )
    doc.addPageTemplates(
        [
            PageTemplate(
                id="brief",
                frames=[frame],
                onPage=lambda c, d: _header_footer(c, d, data),
            )
        ]
    )
    doc.build(build_story(data))
    return buffer.getvalue()
