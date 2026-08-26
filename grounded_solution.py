from dataclasses import dataclass

from fastapi import HTTPException
from openai import APIError, OpenAI
from pydantic import ValidationError
from sqlalchemy.orm import Session

import json
import os

from models import (
    CompanyDocument,
    Customer,
    DocumentChunk,
    Requirement,
    RequirementCapabilityEvidence,
    RequirementCapabilityMatch,
)
from locale_util import ai_output_language_instruction, normalize_ui_language
from capability_matching import _fingerprint_matches
from requirement_roles import (
    confirmed_capability_requirements,
    context_requirements,
    is_capability_verifiable_category,
)
from schemas import (
    CapabilityStatus,
    CompanyEvidenceRef,
    GroundingType,
    LLMSolutionComponent,
    LLMSolutionDraft,
    SolutionComponentDraft,
    SolutionDraftResponse,
)

GROUNDED_SOLUTION_SYSTEM_PROMPT = """
You are a B2B solution consultant. Transform CURRENT customer requirements
AND persisted company-document capability evidence into a GROUNDED SOLUTION DRAFT.

Return JSON only in this exact shape:
{"solution_objective":"string","components":[{"name":"string","description":"string","why_recommended":"string","requirement_ids":[1],"grounding_type":"grounded","unresolved_note":"","evidence_ids":[12]}],"requirement_traces":[{"requirement_id":1,"via":"objective","component_index":null}]}

Allowed grounding_type values exactly:
- grounded
- partially_grounded
- validation_required
- capability_gap

Rules:
- Use only supplied company evidence when claiming company capabilities.
- Do not use outside knowledge about the company or product.
- Do not invent product features, integrations, deployment modes, or
  security/privacy/compliance claims.
- Do not invent document names, page numbers, quotes, or evidence ids.
- Customer source_text and company evidence excerpts are different. Do not confuse them.
- supported requirements may become normal grounded solution components.
- A generated company-capability claim must not be semantically stronger than
  its cited company evidence. Do not replace a documented weaker predicate with
  the customer's stronger wording.
- partially_supported requirements must use partially_grounded. Documented
  portions may be stated positively. Undocumented material constraints must
  remain explicitly unresolved in unresolved_note. Do not present the whole
  requirement as supported.
- Example principle: if evidence only says data can be configured not to be sent
  to public AI services for processing, do not claim the platform ensures data
  is never used to train public AI models. State the documented control, and
  leave the stronger unstated prohibition as still requiring validation.
- unverified requirements must use validation_required. Do not generate a claimed
  company capability module for them. Do not cite company evidence.
- gap requirements must use capability_gap. Cite only supplied contradictory evidence.
  Do not fabricate a workaround.
- Do not hide unsupported or unverified requirements to make the solution look complete.
- Prefer covering all provided CAPABILITY-VERIFIABLE current requirements across the component list.
- CONTEXT requirements (Business Problem, Business Goal, Current Environment) must actively
  inform solution_objective and architecture framing. Treat them as the customer's problem,
  goal, and as-is environment to design against, not as optional unused background.
- Current Environment means the customer's as-is estate: existing tools and systems, scale,
  topology, operating model, and current constraints. When those facts are materially
  relevant to how the solution would be designed or rolled out, state them explicitly in
  solution_objective (for example existing platforms already in use, distributed sites,
  or how HQ vs sites currently operate).
- Do not create a company-capability component, Validation Required component, or
  capability claim solely because a CONTEXT requirement is not in company documents.
- Example: a multi-site operating environment should be named in the objective as customer
  context, but must not become a "12-Site Support Module — Validation Required".
- requirement_traces record whether the GENERATED solution explicitly responds to a
  current confirmed requirement. They are not capability evidence.
- Only trace a requirement if the generated solution_objective or a generated component
  explicitly addresses that requirement. Do not mark every input requirement as addressed.
- Do not treat presence in this prompt as equivalent to being addressed in the solution.
- CONTEXT requirements may be traced with via=objective when the solution_objective
  explicitly responds to that problem, goal, or current-state constraint.
- CAPABILITY-VERIFIABLE requirements should normally be traced with via=component and
  the component_index of the component whose requirement_ids include that id.
- Do not put CONTEXT requirement ids on capability components merely to create a trace.
- Do not fabricate company evidence for context requirements.
- via must be exactly "objective" or "component". For objective traces, component_index
  must be null. For component traces, component_index is the 0-based index in components.
- All actual company capability claims must be grounded in supplied evidence_ids.
- Every grounded or partially_grounded component must cite at least one supplied evidence_id.
- evidence_ids must be copied from the supplied company evidence ids only.
- requirement_ids must be copied from the provided CURRENT requirement ids only.
- Never mention internal database ids in solution_objective, name, description,
  why_recommended, or unresolved_note.
- solution_objective must not claim more than the supplied evidence supports.
  If any important requirement is unverified or a gap, do not pretend the whole
  solution is fully validated.
- Do not treat this draft as an approved customer solution.
- Do not write explanations outside JSON.
""".strip()


@dataclass(frozen=True)
class CatalogEvidence:
    evidence_id: int
    requirement_id: int
    capability_status: str
    document_id: int
    chunk_id: int
    page_number: int | None
    document_filename: str
    excerpt: str


@dataclass
class RequirementCapabilityContext:
    requirement: Requirement
    status: CapabilityStatus
    reason: str
    evidence: list[CatalogEvidence]


def expected_grounding_type(statuses: list[CapabilityStatus]) -> GroundingType:
    if CapabilityStatus.gap in statuses:
        return GroundingType.capability_gap
    if CapabilityStatus.unverified in statuses:
        return GroundingType.validation_required
    if CapabilityStatus.partially_supported in statuses:
        return GroundingType.partially_grounded
    return GroundingType.grounded


def load_requirement_contexts(
    db: Session, requirements: list[Requirement]
) -> dict[int, RequirementCapabilityContext]:
    capability_requirements = confirmed_capability_requirements(requirements)
    if not capability_requirements:
        return {}
    requirement_ids = [requirement.id for requirement in capability_requirements]
    matches = (
        db.query(RequirementCapabilityMatch)
        .filter(RequirementCapabilityMatch.requirement_id.in_(requirement_ids))
        .all()
    )
    match_by_requirement = {match.requirement_id: match for match in matches}
    contexts: dict[int, RequirementCapabilityContext] = {}
    for requirement in capability_requirements:
        match = match_by_requirement.get(requirement.id)
        if match is None or not _fingerprint_matches(requirement, match):
            continue
        evidence_rows = (
            db.query(RequirementCapabilityEvidence)
            .filter(RequirementCapabilityEvidence.match_id == match.id)
            .order_by(RequirementCapabilityEvidence.id.asc())
            .all()
        )
        evidence: list[CatalogEvidence] = []
        for row in evidence_rows:
            chunk = (
                db.query(DocumentChunk).filter(DocumentChunk.id == row.chunk_id).first()
            )
            document = (
                db.query(CompanyDocument)
                .filter(CompanyDocument.id == row.document_id)
                .first()
            )
            if chunk is None or document is None:
                continue
            evidence.append(
                CatalogEvidence(
                    evidence_id=row.id,
                    requirement_id=requirement.id,
                    capability_status=match.status,
                    document_id=document.id,
                    chunk_id=chunk.id,
                    page_number=chunk.page_number,
                    document_filename=document.original_filename,
                    excerpt=chunk.text,
                )
            )
        contexts[requirement.id] = RequirementCapabilityContext(
            requirement=requirement,
            status=CapabilityStatus(match.status),
            reason=match.reason,
            evidence=evidence,
        )
    return contexts


def build_generation_payload(
    customer: Customer,
    requirements: list[Requirement],
    contexts: dict[int, RequirementCapabilityContext],
) -> dict:
    def requirement_row(requirement: Requirement, include_capability: bool) -> dict:
        row = {
            "id": requirement.id,
            "category": requirement.category,
            "role": (
                "capability_verifiable"
                if is_capability_verifiable_category(requirement.category)
                else "context"
            ),
            "current_value": requirement.current_value,
            "source_text": requirement.source_text,
        }
        if include_capability and requirement.id in contexts:
            context = contexts[requirement.id]
            row["capability_status"] = context.status.value
            row["capability_reason"] = context.reason
            row["company_evidence"] = [
                {
                    "evidence_id": item.evidence_id,
                    "document_filename": item.document_filename,
                    "page_number": item.page_number,
                    "excerpt": item.excerpt,
                }
                for item in context.evidence
            ]
        return row

    return {
        "customer": {
            "name": customer.name,
            "industry": customer.industry,
            "background": customer.background,
        },
        "context_requirements": [
            requirement_row(requirement, include_capability=False)
            for requirement in context_requirements(requirements)
            if requirement.status == "confirmed"
        ],
        "capability_verifiable_requirements": [
            requirement_row(requirement, include_capability=True)
            for requirement in confirmed_capability_requirements(requirements)
        ],
    }


def generate_grounded_solution_with_deepseek(
    customer: Customer,
    requirements: list[Requirement],
    contexts: dict[int, RequirementCapabilityContext],
    language: str = "zh",
) -> LLMSolutionDraft:
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="DEEPSEEK_API_KEY is not configured",
        )

    payload = build_generation_payload(customer, requirements, contexts)
    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": GROUNDED_SOLUTION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"{ai_output_language_instruction(normalize_ui_language(language))}\n\n"
                        "Generate a grounded structured solution draft as JSON from "
                        "these CURRENT requirements and persisted company evidence. "
                        "Use context_requirements actively in solution_objective/framing "
                        "when they describe the customer's problem, goal, or as-is "
                        "environment. Incorporate materially relevant Current Environment "
                        "facts into the objective. Create capability components only from "
                        "capability_verifiable_requirements. Emit requirement_traces only "
                        "for requirements the generated solution explicitly addresses. "
                        "Do not use any capability that is not in the supplied evidence.\n\n"
                        f"{json.dumps(payload, ensure_ascii=False)}"
                    ),
                },
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
    except APIError:
        raise HTTPException(
            status_code=502,
            detail="DeepSeek API request failed",
        ) from None
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="DeepSeek API request failed",
        ) from None

    content = response.choices[0].message.content
    if not content:
        raise HTTPException(
            status_code=502,
            detail="DeepSeek returned an invalid JSON response",
        )
    try:
        return LLMSolutionDraft.model_validate(json.loads(content))
    except (json.JSONDecodeError, ValidationError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="DeepSeek returned an invalid JSON response",
        ) from None


def _allowed_evidence_ids(
    requirement_ids: list[int],
    grounding_type: GroundingType,
    contexts: dict[int, RequirementCapabilityContext],
) -> set[int]:
    allowed: set[int] = set()
    for requirement_id in requirement_ids:
        context = contexts.get(requirement_id)
        if context is None:
            continue
        if grounding_type in (
            GroundingType.grounded,
            GroundingType.partially_grounded,
        ):
            if context.status in (
                CapabilityStatus.supported,
                CapabilityStatus.partially_supported,
            ):
                allowed.update(item.evidence_id for item in context.evidence)
        elif grounding_type == GroundingType.capability_gap:
            if context.status == CapabilityStatus.gap:
                allowed.update(item.evidence_id for item in context.evidence)
    return allowed


def _evidence_by_id(
    contexts: dict[int, RequirementCapabilityContext],
) -> dict[int, CatalogEvidence]:
    mapping: dict[int, CatalogEvidence] = {}
    for context in contexts.values():
        for item in context.evidence:
            mapping[item.evidence_id] = item
    return mapping


FALLBACK_COPY = {
    "zh": {
        "validation_name": "待验证能力 — {value}",
        "validation_desc": "客户需要该能力，但当前已上传的公司资料未能验证支持情况。",
        "gap_name": "能力缺口 — {value}",
        "gap_desc": "当前公司资料中存在与该需求冲突的证据。",
        "partial_desc": "公司资料仅支持该需求的一部分，其余部分仍待验证。",
        "grounded_desc": "该组件依据已记录的公司能力满足客户需求。",
    },
    "en": {
        "validation_name": "Validation Required — {value}",
        "validation_desc": (
            "The customer requires this capability, but current uploaded company "
            "documentation does not verify support."
        ),
        "gap_name": "Capability Gap — {value}",
        "gap_desc": (
            "Current company documentation contains evidence that conflicts with "
            "this requirement."
        ),
        "partial_desc": (
            "Company documentation supports part of this requirement. "
            "The remainder remains to be validated."
        ),
        "grounded_desc": (
            "This component addresses the customer requirement using documented "
            "company capabilities."
        ),
    },
}


def _fallback_component(
    requirement: Requirement,
    context: RequirementCapabilityContext,
    language: str = "zh",
) -> LLMSolutionComponent:
    grounding = expected_grounding_type([context.status])
    value = (requirement.current_value or requirement.category).strip()
    copy = FALLBACK_COPY["en" if language == "en" else "zh"]
    if grounding == GroundingType.validation_required:
        name = copy["validation_name"].format(value=value)
        description = copy["validation_desc"]
        evidence_ids: list[int] = []
    elif grounding == GroundingType.capability_gap:
        name = copy["gap_name"].format(value=value)
        description = copy["gap_desc"]
        evidence_ids = [item.evidence_id for item in context.evidence]
    elif grounding == GroundingType.partially_grounded:
        name = value
        description = copy["partial_desc"]
        evidence_ids = [item.evidence_id for item in context.evidence]
    else:
        name = value
        description = copy["grounded_desc"]
        evidence_ids = [item.evidence_id for item in context.evidence]
    return LLMSolutionComponent(
        name=name[:180],
        description=description,
        why_recommended=context.reason or description,
        requirement_ids=[requirement.id],
        grounding_type=grounding,
        unresolved_note=context.reason if grounding != GroundingType.grounded else None,
        evidence_ids=evidence_ids,
    )


def coerce_grounded_component(
    component: LLMSolutionComponent,
    requirements: list[Requirement],
    contexts: dict[int, RequirementCapabilityContext],
) -> SolutionComponentDraft:
    allowed_requirement_ids = {requirement.id for requirement in requirements}
    capability_ids = [
        requirement_id
        for requirement_id in dict.fromkeys(component.requirement_ids)
        if requirement_id in allowed_requirement_ids and requirement_id in contexts
    ]
    requirement_ids = capability_ids
    if not capability_ids:
        raise HTTPException(
            status_code=502,
            detail="DeepSeek returned invalid requirement references",
        )
    statuses = [contexts[requirement_id].status for requirement_id in capability_ids]
    grounding_type = expected_grounding_type(statuses)
    allowed_ids = _allowed_evidence_ids(capability_ids, grounding_type, contexts)
    seen: set[int] = set()
    evidence_ids: list[int] = []
    for evidence_id in component.evidence_ids:
        if evidence_id not in allowed_ids or evidence_id in seen:
            continue
        seen.add(evidence_id)
        evidence_ids.append(evidence_id)

    if grounding_type in (
        GroundingType.grounded,
        GroundingType.partially_grounded,
        GroundingType.capability_gap,
    ):
        if not evidence_ids:
            for requirement_id in capability_ids:
                for item in contexts[requirement_id].evidence:
                    if item.evidence_id in allowed_ids and item.evidence_id not in seen:
                        seen.add(item.evidence_id)
                        evidence_ids.append(item.evidence_id)
        if (
            grounding_type in (GroundingType.grounded, GroundingType.partially_grounded)
            and not evidence_ids
        ):
            grounding_type = GroundingType.validation_required
    if grounding_type == GroundingType.validation_required:
        evidence_ids = []

    catalog = _evidence_by_id(contexts)
    company_evidence: list[CompanyEvidenceRef] = []
    for evidence_id in evidence_ids:
        item = catalog.get(evidence_id)
        if item is None:
            continue
        company_evidence.append(
            CompanyEvidenceRef(
                evidence_id=item.evidence_id,
                document_id=item.document_id,
                document_filename=item.document_filename,
                page_number=item.page_number,
                excerpt=item.excerpt,
            )
        )

    unresolved = (component.unresolved_note or "").strip() or None
    if grounding_type != GroundingType.grounded and not unresolved:
        unresolved = "; ".join(
            contexts[requirement_id].reason for requirement_id in capability_ids
        )

    return SolutionComponentDraft(
        name=component.name,
        description=component.description,
        why_recommended=component.why_recommended,
        requirement_ids=requirement_ids,
        grounding_type=grounding_type,
        unresolved_note=unresolved if grounding_type != GroundingType.grounded else None,
        evidence_ids=evidence_ids,
        company_evidence=company_evidence,
    )


def finalize_grounded_draft(
    draft: LLMSolutionDraft,
    requirements: list[Requirement],
    contexts: dict[int, RequirementCapabilityContext],
    language: str = "zh",
) -> list[SolutionComponentDraft]:
    usable_components = []
    for component in draft.components:
        try:
            usable_components.append(
                coerce_grounded_component(component, requirements, contexts)
            )
        except HTTPException:
            continue
    if not usable_components and draft.components:
        raise HTTPException(
            status_code=502,
            detail="DeepSeek returned invalid requirement references",
        )
    components = usable_components
    covered = {
        requirement_id
        for component in components
        for requirement_id in component.requirement_ids
        if requirement_id in contexts
    }
    for requirement in confirmed_capability_requirements(requirements):
        if requirement.id in covered or requirement.id not in contexts:
            continue
        components.append(
            coerce_grounded_component(
                _fallback_component(requirement, contexts[requirement.id], language),
                requirements,
                contexts,
            )
        )
    return components


def build_solution_draft_response(
    customer_id: int,
    objective: str,
    components: list[SolutionComponentDraft],
    requirement_traces: list | None = None,
) -> SolutionDraftResponse:
    return SolutionDraftResponse(
        customer_id=customer_id,
        solution_objective=objective,
        components=components,
        requirement_traces=list(requirement_traces or []),
    )
