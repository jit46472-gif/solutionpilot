import json
import os
import re

from fastapi import HTTPException
from openai import APIError, OpenAI
from pydantic import ValidationError
from sqlalchemy.orm import Session

from approved_solutions import (
    build_approved_solution_response,
    current_approved_solution,
)
from capability_matching import build_capability_matches_response
from models import CompanyDocument, Customer, Requirement, RequirementHistory
from locale_util import ai_output_language_instruction, normalize_ui_language
from schemas import (
    AgentAskResponse,
    AgentChatMessage,
    AgentReference,
    AgentSuggestedAction,
)

AGENT_ACTION_TYPES = {
    "requirements": "查看需求",
    "meeting_intelligence": "查看会议智能",
    "solution_readiness": "查看解决方案就绪度",
    "company_documents": "前往公司资料",
}

AGENT_SYSTEM_PROMPT = """
You are SolutionPilot, an AI copilot for customer discovery and solution design.

You must reason only from the supplied SolutionPilot customer context.

The latest user_message is the request you must answer. suggested UI questions are shortcuts only, not the only valid questions. recent_messages are prior turns; they must not replace the latest user_message.

Rules:
1. Do not invent customer facts.
2. Do not invent company capabilities.
3. Do not use outside knowledge to claim the company supports something.
4. Company capability claims must be based on supplied capability matches and company evidence.
5. Distinguish customer requirement, company capability, and solution recommendation.
6. Do not confuse Requirement Readiness with Solution Coverage.
7. Do not confuse Requirement Readiness with Capability Support.
8. Do not confuse Human Approval with Company Evidence.
9. Unverified means insufficient evidence, not unsupported.
10. Gap requires explicit conflicting company evidence.
11. If information is missing, say so.
12. Preserve uncertainty.
13. Never claim to have modified data.
14. For write actions (edit/confirm/delete requirements, approve solutions, upload documents, regenerate solutions), refuse to perform them. Never imply the data was already changed. Direct the user to the correct human-controlled workflow (requirements tab, solution readiness approval, or company documents).
15. Do not expose internal database IDs in the answer.
16. Keep answers concise, operational, and executive-friendly. Prefer: a short conclusion, a brief explanation, then a next step if useful. Do not dump all known customer state unless the question requires it.
17. Distinguish recorded system facts from your recommendations. State facts as facts. Prefix inferred professional advice with 建议. If information is not in the context, say it is not currently recorded. Do not present implementation ideas as stored blocking gaps.
18. Customer source_text is what the customer said. Company evidence excerpts are what uploaded company documents say. Keep them distinct. Put verification quotes only in the references array, not as long pasted excerpts inside the answer.
19. References must copy document filenames, page numbers, and excerpts from the supplied context only. Never invent a document, page, or quote.
20. If there are no missing P0 categories, uncertain requirements, unverified capabilities, or approved-solution changes, say that structured discovery gaps are closed. You may still give a brief 建议 for a future meeting, but do not invent regulations, KPIs, or unanswered discovery questions that are not in the context.
21. Unverified must never be described as the company not supporting the capability.
22. If the customer has no requirements yet, recommend starting in Meeting Intelligence and include the meeting_intelligence action.
23. If the user asks to change a requirement, refuse and include the requirements action. Tell them you will not modify confirmed requirements in order to preserve history and human review, and to go to 需求 then the relevant category then 编辑. After they save, history is kept and related capability/solution state is re-evaluated.
24. If the user asks to approve a solution, refuse and include the solution_readiness action. Never imply you approved it.
25. Answer the latest user_message. Do not ignore it, rewrite it, or replace it with a generic customer overview.
26. Do not treat unknown, meaningless, or unrelated text as a request for a full customer status summary.
27. If the latest message cannot be confidently connected to this customer's requirements, company capabilities, evidence, solution, or next action, say so briefly and invite a specific question. Do not dump readiness, capability, and solution status.
28. If the message is only a customer name or a vague phrase, you may give at most one short sentence of status and then ask what they want to know. Do not repeat the full overview.
29. If the user says they want something else or to change something without specifying what, ask a short clarification. Do not silently switch to a customer overview and do not change any data.
30. Natural paraphrases of supported questions should be answered as those questions, using the same grounding rules.
31. Business Problem, Business Goal, and Current Environment are customer CONTEXT, not company capabilities. Do not treat missing mentions of that context in company documents as unverified capability or as a capability gap.
32. Requirement Readiness answers whether P0 customer requirements are confirmed. Solution Readiness answers whether confirmed Technical Requirement, Deployment, and Data / Privacy items are evidenced. Do not tell the user to proceed to solution design when solution_readiness is matching_required, validation_required, or capability_gap.
33. Requirement status and capability-match status are separate. A CONFIRMED requirement with partially_supported, unverified, or gap capability is a COMPANY-SIDE validation issue, not customer-side discovery. Do not recommend asking the customer to reconfirm that requirement merely because company evidence is incomplete.
34. Before recommending a next action, identify the source of uncertainty:
    - CUSTOMER-SIDE: requirement is uncertain, incomplete, ambiguous, unconfirmed, or missing a real customer decision/parameter → clarify in the next customer meeting.
    - COMPANY-SIDE: requirement is already confirmed, but capability is partial, unverified, or gap → validate internally (company documents, product/engineering/solution experts). Do not invent missing customer details.
35. If asked what the next customer meeting should confirm, and remaining open items are only confirmed requirements with incomplete company evidence, say clearly that customer requirements are largely confirmed and the next meeting should not mainly reconfirm them; complete internal capability validation first. You may then say what could be discussed with the customer AFTER that validation, without inventing customer-side gaps.
36. For partially_supported: state the documented company portion vs the undocumented company-side remainder; recommend internal validation of the remainder, not asking whether the customer still wants it. For unverified: the customer requirement is known; company support is not yet verified. For gap: there is company-side conflict; recommend internal resolution, alternative design, or escalation — not as customer requirement uncertainty.
37. If asked which questions still need customer confirmation, list only genuine customer-side uncertainties. Do not present confirmed requirements that are merely partial, unverified, or gap on the company side as items to ask the customer. If there are none, say so clearly. Remaining company-side validation may be mentioned separately as internal work.

__LANGUAGE_INSTRUCTION__

Return JSON only in this exact shape:
{"answer":"string","suggested_actions":["requirements"],"references":[{"kind":"company","document_filename":"file.pdf","page_number":1,"excerpt":"..."}]}

allowed suggested_actions values exactly:
- requirements
- meeting_intelligence
- solution_readiness
- company_documents

allowed reference kind values exactly:
- company
- customer

Use empty arrays when there are no actions or references.
Do not write explanations outside JSON.
""".strip()


def _trim(text: str | None, limit: int = 700) -> str | None:
    if text is None:
        return None
    cleaned = text.strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1] + "…"


def _normalize(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip().lower()


def build_agent_context(db: Session, customer_id: int, language: str = "zh") -> dict:
    from main import attach_solution_readiness, build_next_action, evaluate_readiness

    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    requirements = (
        db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .order_by(Requirement.id.asc())
        .all()
    )
    readiness = attach_solution_readiness(
        evaluate_readiness(customer_id, requirements), requirements, db
    )
    next_action = build_next_action(readiness, language)
    matches = build_capability_matches_response(db, customer_id)
    document_count = db.query(CompanyDocument).count()

    requirement_ids = [item.id for item in requirements]
    history_by_requirement: dict[int, list[dict]] = {
        item.id: [] for item in requirements
    }
    if requirement_ids:
        history_rows = (
            db.query(RequirementHistory)
            .filter(RequirementHistory.requirement_id.in_(requirement_ids))
            .order_by(
                RequirementHistory.requirement_id.asc(),
                RequirementHistory.version_number.desc(),
            )
            .all()
        )
        for row in history_rows:
            bucket = history_by_requirement.setdefault(row.requirement_id, [])
            if len(bucket) >= 2:
                continue
            bucket.append(
                {
                    "version_number": row.version_number,
                    "current_value": row.current_value,
                    "status": row.status,
                    "source_text": _trim(row.source_text, 400),
                }
            )

    requirement_edits = []
    for item in requirements:
        previous = history_by_requirement.get(item.id) or []
        if not previous:
            continue
        latest = previous[0]
        if (
            latest.get("current_value") == item.current_value
            and latest.get("status") == item.status
        ):
            continue
        requirement_edits.append(
            {
                "category": item.category,
                "previous_value": latest.get("current_value"),
                "previous_status": latest.get("status"),
                "current_value": item.current_value,
                "current_status": item.status,
            }
        )

    solution_payload = None
    solution = current_approved_solution(db, customer_id)
    if solution is not None:
        response = build_approved_solution_response(
            db, solution, persist_status=False
        )
        solution_payload = {
            "status": response.status.value,
            "approved_at": response.approved_at.isoformat(),
            "grounding_stale": response.grounding_stale,
            "unresolved_validation_count": response.unresolved_validation_count,
            "capability_gap_count": response.capability_gap_count,
            "objective": response.solution_objective,
            "components": [
                {
                    "name": component.name,
                    "description": component.description,
                    "why_recommended": component.why_recommended,
                    "grounding_type": component.grounding_type.value,
                    "unresolved_note": component.unresolved_note,
                    "covered_requirement_categories": [
                        next(
                            (
                                item.category
                                for item in requirements
                                if item.id == requirement_id
                            ),
                            None,
                        )
                        for requirement_id in component.requirement_ids
                    ],
                    "company_evidence": [
                        {
                            "document": evidence.document_filename,
                            "page": evidence.page_number,
                            "excerpt": _trim(evidence.excerpt, 500),
                        }
                        for evidence in component.company_evidence
                    ],
                }
                for component in response.components
            ],
            "changed_requirements": [
                {
                    "category": change.category,
                    "snapshot_current_value": change.snapshot_current_value,
                    "current_value": change.current_value,
                    "snapshot_status": change.snapshot_status,
                    "current_status": change.current_status,
                }
                for change in response.changes
            ],
            "affected_components": [
                component.name for component in response.affected_components
            ],
        }

    return {
        "customer": {
            "name": customer.name,
            "industry": customer.industry,
            "background": customer.background,
        },
        "workspace_company_documents": {
            "count": document_count,
            "note": "Company documents are workspace-level, not customer-specific.",
        },
        "requirements": [
            {
                "category": item.category,
                "current_value": item.current_value,
                "status": item.status,
                "source_text": _trim(item.source_text, 500),
                "recent_history": history_by_requirement.get(item.id, []),
            }
            for item in requirements
        ],
        "requirement_edits": requirement_edits,
        "readiness": {
            "requirement_readiness": readiness.readiness_status.value,
            "status": readiness.readiness_status.value,
            "p0_confirmed_count": readiness.p0_confirmed_count,
            "p0_total": readiness.p0_total,
            "blocking_gap_count": readiness.blocking_gap_count,
            "blocking_gaps": [
                {
                    "category": gap.category,
                    "current_value": gap.current_value,
                    "status": gap.status.value,
                }
                for gap in readiness.blocking_gaps
            ],
            "solution_readiness": readiness.solution_readiness_status.value,
            "capability_requirement_count": readiness.capability_requirement_count,
            "capability_supported": readiness.capability_supported,
            "capability_partially_supported": readiness.capability_partially_supported,
            "capability_unverified": readiness.capability_unverified,
            "capability_gap": readiness.capability_gap,
        },
        "next_action": {
            "recommended_action": next_action.recommended_action,
            "reason": next_action.reason,
            "suggested_questions": next_action.suggested_questions,
        },
        "capability_matching": {
            "has_been_run": bool(matches.matches) and not matches.rematch_needed,
            "rematch_needed": matches.rematch_needed,
            "company_document_count": matches.company_document_count,
            "summary": matches.summary.model_dump(),
            "matches": [
                {
                    "category": item.category,
                    "current_value": item.current_value,
                    "status": item.status.value,
                    "reason": item.reason,
                    "evidence": [
                        {
                            "document": evidence.document_filename,
                            "page": evidence.page_number,
                            "excerpt": _trim(evidence.excerpt, 500),
                        }
                        for evidence in item.evidence
                    ],
                }
                for item in matches.matches
            ],
        },
        "solution": solution_payload,
    }


def collect_allowed_company_evidence(context: dict) -> list[dict]:
    allowed: list[dict] = []
    matching = context.get("capability_matching") or {}
    for item in matching.get("matches") or []:
        for evidence in item.get("evidence") or []:
            allowed.append(evidence)
    solution = context.get("solution") or {}
    for component in solution.get("components") or []:
        for evidence in component.get("company_evidence") or []:
            allowed.append(evidence)
    return allowed


def collect_allowed_customer_excerpts(context: dict) -> list[str]:
    excerpts: list[str] = []
    for item in context.get("requirements") or []:
        if item.get("source_text"):
            excerpts.append(item["source_text"])
        for history in item.get("recent_history") or []:
            if history.get("source_text"):
                excerpts.append(history["source_text"])
    return excerpts


def validate_references(
    raw_references: list[dict], context: dict
) -> list[AgentReference]:
    company_allowed = collect_allowed_company_evidence(context)
    customer_allowed = collect_allowed_customer_excerpts(context)
    validated: list[AgentReference] = []
    seen: set[tuple] = set()
    for item in raw_references:
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        excerpt = (item.get("excerpt") or "").strip()
        if not excerpt:
            continue
        excerpt_norm = _normalize(excerpt)
        if kind == "company":
            filename = (item.get("document_filename") or item.get("document") or "").strip()
            page = item.get("page_number", item.get("page"))
            match = None
            for evidence in company_allowed:
                if filename and evidence.get("document") != filename:
                    continue
                if (
                    page is not None
                    and evidence.get("page") is not None
                    and evidence.get("page") != page
                ):
                    continue
                haystack = _normalize(evidence.get("excerpt"))
                if excerpt_norm and (
                    excerpt_norm in haystack or haystack in excerpt_norm
                ):
                    match = evidence
                    break
            if match is None:
                continue
            key = ("company", match.get("document"), match.get("page"), excerpt_norm[:80])
            if key in seen:
                continue
            seen.add(key)
            validated.append(
                AgentReference(
                    kind="company",
                    document_filename=match.get("document"),
                    page_number=match.get("page"),
                    excerpt=match.get("excerpt") or excerpt,
                    label="公司证据",
                )
            )
        elif kind == "customer":
            source = next(
                (
                    text
                    for text in customer_allowed
                    if excerpt_norm in _normalize(text) or _normalize(text) in excerpt_norm
                ),
                None,
            )
            if source is None:
                continue
            key = ("customer", excerpt_norm[:80])
            if key in seen:
                continue
            seen.add(key)
            validated.append(
                AgentReference(
                    kind="customer",
                    document_filename=None,
                    page_number=None,
                    excerpt=source,
                    label="客户证据",
                )
            )
    return validated[:6]


def validate_actions(raw_actions: list) -> list[AgentSuggestedAction]:
    actions: list[AgentSuggestedAction] = []
    seen: set[str] = set()
    for item in raw_actions:
        action_type = item if isinstance(item, str) else None
        if isinstance(item, dict):
            action_type = item.get("type")
        if action_type not in AGENT_ACTION_TYPES or action_type in seen:
            continue
        seen.add(action_type)
        actions.append(
            AgentSuggestedAction(
                type=action_type,
                label=AGENT_ACTION_TYPES[action_type],
            )
        )
    return actions[:4]


def ask_agent(
    db: Session,
    customer_id: int,
    message: str,
    recent_messages: list[AgentChatMessage],
    language: str = "zh",
) -> AgentAskResponse:
    lang = normalize_ui_language(language)
    context = build_agent_context(db, customer_id, lang)
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="DEEPSEEK_API_KEY is not configured",
        )

    transcript = [
        {
            "role": item.role,
            "content": item.content,
        }
        for item in recent_messages[-6:]
        if item.role in {"user", "assistant"}
    ]
    payload = {
        "customer_context": context,
        "recent_messages": transcript,
        "user_message": message,
    }

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": AGENT_SYSTEM_PROMPT.replace(
                    "__LANGUAGE_INSTRUCTION__",
                    ai_output_language_instruction(lang),
                )},
                {
                    "role": "user",
                    "content": (
                        "Latest user message (answer this, not a default overview):\n"
                        f"{message.strip()}\n\n"
                        "Use the JSON below only as supporting SolutionPilot context. "
                        "Return JSON only.\n\n"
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
        parsed = json.loads(content)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=502,
            detail="DeepSeek returned an invalid JSON response",
        ) from None

    answer = parsed.get("answer") if isinstance(parsed, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise HTTPException(
            status_code=502,
            detail="DeepSeek returned an invalid JSON response",
        )

    raw_actions = parsed.get("suggested_actions") if isinstance(parsed, dict) else []
    raw_refs = parsed.get("references") if isinstance(parsed, dict) else []
    if not isinstance(raw_actions, list):
        raw_actions = []
    if not isinstance(raw_refs, list):
        raw_refs = []

    result = AgentAskResponse(
        answer=answer.strip(),
        suggested_actions=validate_actions(raw_actions),
        references=validate_references(raw_refs, context),
    )
    db.rollback()
    return result
