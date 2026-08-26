import json
import os
import re
from dataclasses import dataclass

from fastapi import HTTPException
from openai import APIError, OpenAI
from pydantic import ValidationError
from sqlalchemy.orm import Session

from models import (
    CompanyDocument,
    DocumentChunk,
    Requirement,
    RequirementCapabilityEvidence,
    RequirementCapabilityMatch,
)
from locale_util import ai_output_language_instruction, normalize_ui_language
from requirement_roles import (
    confirmed_capability_requirements,
    is_capability_verifiable_category,
)
from schemas import (
    CapabilityEvidenceResponse,
    CapabilityMatchItem,
    CapabilityMatchesResponse,
    CapabilityMatchSummary,
    CapabilityStatus,
    LLMCapabilityJudgeResult,
)

TOP_K = 5
CONFIRMED_STATUS = "confirmed"
TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]+", re.IGNORECASE)
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "into",
    "is",
    "it",
    "must",
    "of",
    "on",
    "or",
    "our",
    "should",
    "the",
    "their",
    "this",
    "to",
    "we",
    "with",
}

CAPABILITY_JUDGE_SYSTEM_PROMPT = """
You are a capability evidence judge for a B2B solution consultancy.

Return JSON only in this exact shape:
{"constraint_assessments":[{"constraint":"string","directly_evidenced":false,"contradicted":false,"evidence_chunk_ids":[1],"note":""}],"status":"unverified","reason":"string","evidence_chunk_ids":[1]}

Allowed status values exactly:
- supported
- partially_supported
- gap
- unverified

Judge ONLY from the supplied company-document chunks. Do not use outside
knowledge. Do not assume undocumented capabilities. Do not invent a document,
page, chunk, quote, product, or feature. Cited evidence_chunk_ids must be
supplied chunk_id values only. Retrieval relevance is not capability support.

CONSTRAINT MAP (required):
Decompose the CUSTOMER requirement text into material constraints. Constraints
must come from the customer text only. Do not manufacture customer constraints
from company evidence. Material constraints may include, where present in the
customer text: action/predicate, object, named product or integration,
deployment topology, location/jurisdiction, duration/retention, quantity/scale,
mandatory vs optional/configurable behavior, operational condition,
prohibition/exclusion, and workflow or approval condition. Example instances of
the same customer control class may be one constraint. Do not split example
instances of one control class into separate constraints that fail on their
own when the class itself is directly evidenced. If the customer requires
using a named product/integration and also not replacing it, and cited
evidence establishes that same named integration and does not describe
replacing it, both of those customer constraints may be directly_evidenced
true.

For each customer constraint set:
- directly_evidenced=true only if cited chunks DIRECTLY establish that SAME
  customer predicate (same action, object, scope, name, location, duration,
  mandatory/optional, condition, or prohibition as stated).
- directly_evidenced=false if evidence is merely related, adjacent, weaker,
  broader, differently scoped, purpose-aligned, a generic class, a different
  named product, optional/configurable when the customer required mandatory,
  or a different use/purpose/data-path than the customer named.
- contradicted=true only if cited chunks explicitly contradict, rule out, or
  state inability to satisfy that constraint. Absence is not contradiction.
- note may record related context; it must not claim a false constraint is
  proven.

STATUS MUST FOLLOW THE MAP:
1. If any constraint has contradicted=true: gap
2. Else if every constraint has directly_evidenced=true: supported
3. Else if at least one is true AND at least one is false: partially_supported
4. Else (all false, or no customer constraints): unverified

Related evidence alone cannot make a constraint true and cannot produce
partially_supported.

REASON must follow the map. Positive documented claims only for constraints
with directly_evidenced=true. Constraints with directly_evidenced=false must be
described as not directly established. Do not write that related evidence
supports the intent of a false constraint.

Write reason in the requested UI language. Do not translate company-document
excerpts. Do not write explanations outside JSON.
""".strip()


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: DocumentChunk
    filename: str
    score: float


@dataclass(frozen=True)
class ConstraintAssessment:
    constraint: str
    directly_evidenced: bool
    contradicted: bool
    evidence_chunk_ids: tuple[int, ...]
    note: str


LAST_CONSTRAINT_ASSESSMENTS: dict[int, list[ConstraintAssessment]] = {}


def parse_constraint_assessments(raw) -> list[ConstraintAssessment]:
    if not isinstance(raw, list):
        return []
    assessments: list[ConstraintAssessment] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        constraint = str(item.get("constraint") or "").strip()
        if not constraint:
            continue
        ids: list[int] = []
        seen: set[int] = set()
        for chunk_id in item.get("evidence_chunk_ids") or []:
            try:
                value = int(chunk_id)
            except (TypeError, ValueError):
                continue
            if value in seen:
                continue
            seen.add(value)
            ids.append(value)
        assessments.append(
            ConstraintAssessment(
                constraint=constraint,
                directly_evidenced=bool(item.get("directly_evidenced")),
                contradicted=bool(item.get("contradicted")),
                evidence_chunk_ids=tuple(ids),
                note=str(item.get("note") or "").strip(),
            )
        )
    return assessments


def status_from_constraint_assessments(
    assessments: list[ConstraintAssessment],
) -> CapabilityStatus:
    if any(item.contradicted for item in assessments):
        return CapabilityStatus.gap
    if not assessments:
        return CapabilityStatus.unverified
    evidenced = [item.directly_evidenced for item in assessments]
    if all(evidenced):
        return CapabilityStatus.supported
    if any(evidenced):
        return CapabilityStatus.partially_supported
    return CapabilityStatus.unverified


def evidence_ids_from_assessments(
    assessments: list[ConstraintAssessment],
    allowed_ids: set[int],
    status: CapabilityStatus,
) -> list[int]:
    if status == CapabilityStatus.unverified:
        return []
    selected = [
        item
        for item in assessments
        if item.contradicted or item.directly_evidenced
    ]
    seen: set[int] = set()
    ids: list[int] = []
    for item in selected:
        for chunk_id in item.evidence_chunk_ids:
            if chunk_id not in allowed_ids or chunk_id in seen:
                continue
            seen.add(chunk_id)
            ids.append(chunk_id)
    return ids


def reason_from_constraint_assessments(
    assessments: list[ConstraintAssessment],
    status: CapabilityStatus,
    language: str,
    unverified_reason: str,
) -> str:
    lang = normalize_ui_language(language)
    documented = [
        item.constraint
        for item in assessments
        if item.directly_evidenced and not item.contradicted
    ]
    undocumented = [
        item.constraint
        for item in assessments
        if not item.directly_evidenced and not item.contradicted
    ]
    contradictions = [
        item.constraint
        for item in assessments
        if item.contradicted
    ]
    if status == CapabilityStatus.gap:
        joined = "；".join(contradictions) if lang != "en" else "; ".join(contradictions)
        if lang == "en":
            return f"Company documents explicitly contradict: {joined}."
        return f"公司文档明确与以下客户约束矛盾：{joined}。"
    if status == CapabilityStatus.supported:
        joined = "；".join(documented) if lang != "en" else "; ".join(documented)
        if lang == "en":
            return (
                "Company documents directly establish these customer constraints: "
                f"{joined}."
            )
        return f"公司文档直接建立了以下客户约束：{joined}。"
    if status == CapabilityStatus.partially_supported:
        doc = "；".join(documented) if lang != "en" else "; ".join(documented)
        undoc = "；".join(undocumented) if lang != "en" else "; ".join(undocumented)
        if lang == "en":
            return f"DOCUMENTED: {doc}. UNDOCUMENTED REMAINDER: {undoc}."
        return f"已记载：{doc}。未记载：{undoc}。"
    if undocumented:
        joined = "；".join(undocumented) if lang != "en" else "; ".join(undocumented)
        if lang == "en":
            return (
                "The requested customer constraints are not directly established: "
                f"{joined}."
            )
        return f"以下客户材料约束未被直接证实：{joined}。"
    return unverified_reason


def tokenize(text: str | None) -> list[str]:
    if not text:
        return []
    tokens: list[str] = []
    for raw in TOKEN_RE.findall(text):
        token = raw.lower()
        if token in STOPWORDS:
            continue
        if len(token) <= 1 and not re.fullmatch(r"[\u4e00-\u9fff]+", token):
            continue
        tokens.append(token)
    return tokens


def unique_tokens(text: str | None) -> set[str]:
    return set(tokenize(text))


def query_phrases(requirement: Requirement) -> list[str]:
    phrases: list[str] = []
    value = (requirement.current_value or "").strip().lower()
    if len(value) >= 8:
        phrases.append(value)
    tokens = tokenize(requirement.current_value)
    for size in (4, 3, 2):
        for index in range(0, max(0, len(tokens) - size + 1)):
            phrase = " ".join(tokens[index : index + size])
            if phrase not in phrases:
                phrases.append(phrase)
    return phrases


def retrieval_query_text(requirement: Requirement) -> str:
    parts = [
        requirement.category or "",
        requirement.current_value or "",
        requirement.source_text or "",
    ]
    return " ".join(part for part in parts if part)


def score_chunk(requirement: Requirement, chunk_text: str) -> float:
    query_tokens = unique_tokens(retrieval_query_text(requirement))
    chunk_tokens = unique_tokens(chunk_text)
    overlap = query_tokens & chunk_tokens
    weighted = sum(2.0 if len(token) >= 6 else 1.0 for token in overlap)
    chunk_lower = chunk_text.lower()
    phrase_bonus = 0.0
    for phrase in query_phrases(requirement):
        if phrase and phrase in chunk_lower:
            phrase_bonus += 4.0
    return weighted + phrase_bonus


def retrieve_chunks(
    requirement: Requirement,
    chunks: list[DocumentChunk],
    filenames: dict[int, str],
    top_k: int = TOP_K,
) -> list[RetrievedChunk]:
    scored: list[RetrievedChunk] = []
    for chunk in chunks:
        score = score_chunk(requirement, chunk.text)
        if score <= 0:
            continue
        scored.append(
            RetrievedChunk(
                chunk=chunk,
                filename=filenames.get(chunk.document_id, ""),
                score=score,
            )
        )
    scored.sort(key=lambda item: (-item.score, item.chunk.id))
    return scored[:top_k]


def delete_matches_for_requirement_ids(
    db: Session, requirement_ids: list[int]
) -> None:
    if not requirement_ids:
        return
    match_ids = [
        row.id
        for row in db.query(RequirementCapabilityMatch.id)
        .filter(RequirementCapabilityMatch.requirement_id.in_(requirement_ids))
        .all()
    ]
    if not match_ids:
        return
    db.query(RequirementCapabilityEvidence).filter(
        RequirementCapabilityEvidence.match_id.in_(match_ids)
    ).delete(synchronize_session=False)
    db.query(RequirementCapabilityMatch).filter(
        RequirementCapabilityMatch.id.in_(match_ids)
    ).delete(synchronize_session=False)


def invalidate_matches_for_requirement(db: Session, requirement_id: int) -> None:
    delete_matches_for_requirement_ids(db, [requirement_id])


def invalidate_matches_for_document(db: Session, document_id: int) -> None:
    match_ids: set[int] = set()
    for row in (
        db.query(RequirementCapabilityEvidence.match_id)
        .filter(RequirementCapabilityEvidence.document_id == document_id)
        .all()
    ):
        match_ids.add(row.match_id)
    chunk_ids = [
        row.id
        for row in db.query(DocumentChunk.id)
        .filter(DocumentChunk.document_id == document_id)
        .all()
    ]
    if chunk_ids:
        for row in (
            db.query(RequirementCapabilityEvidence.match_id)
            .filter(RequirementCapabilityEvidence.chunk_id.in_(chunk_ids))
            .all()
        ):
            match_ids.add(row.match_id)
    if not match_ids:
        return
    db.query(RequirementCapabilityEvidence).filter(
        RequirementCapabilityEvidence.match_id.in_(match_ids)
    ).delete(synchronize_session=False)
    db.query(RequirementCapabilityMatch).filter(
        RequirementCapabilityMatch.id.in_(match_ids)
    ).delete(synchronize_session=False)


def _fingerprint_matches(requirement: Requirement, match: RequirementCapabilityMatch) -> bool:
    return (
        match.matched_category == requirement.category
        and match.matched_current_value == requirement.current_value
        and match.matched_status == requirement.status
        and match.matched_source_text == requirement.source_text
    )


def judge_requirement_capability(
    requirement: Requirement,
    retrieved: list[RetrievedChunk],
    language: str = "zh",
) -> LLMCapabilityJudgeResult:
    lang = normalize_ui_language(language)
    unverified_reason = (
        "Uploaded company documents do not contain enough evidence to determine support."
        if lang == "en"
        else "已上传的公司资料没有足够证据判断是否支持该需求。"
    )
    if not retrieved:
        return LLMCapabilityJudgeResult(
            status=CapabilityStatus.unverified,
            reason=unverified_reason,
            evidence_chunk_ids=[],
        )

    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="DEEPSEEK_API_KEY is not configured",
        )

    payload = {
        "requirement": {
            "category": requirement.category,
            "current_value": requirement.current_value,
            "source_text": requirement.source_text,
        },
        "company_evidence_chunks": [
            {
                "chunk_id": item.chunk.id,
                "document_filename": item.filename,
                "page_number": item.chunk.page_number,
                "text": item.chunk.text,
            }
            for item in retrieved
        ],
    }

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": CAPABILITY_JUDGE_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"{ai_output_language_instruction(lang)}\n\n"
                        "Split the CURRENT customer requirement into material "
                        "constraints from the customer text only. For each, set "
                        "directly_evidenced true only if cited chunks establish "
                        "that same predicate. Related or weaker company predicates "
                        "must be directly_evidenced false. Set status from that "
                        "map. Reconstruct reason from the map. Return JSON only.\n\n"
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
        raw = json.loads(content)
        judged = LLMCapabilityJudgeResult.model_validate(raw)
    except (json.JSONDecodeError, ValidationError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="DeepSeek returned an invalid JSON response",
        ) from None

    allowed_ids = {item.chunk.id for item in retrieved}
    assessments = parse_constraint_assessments(raw.get("constraint_assessments"))
    LAST_CONSTRAINT_ASSESSMENTS[requirement.id] = assessments
    if assessments:
        status = status_from_constraint_assessments(assessments)
    else:
        status = judged.status
    valid_ids = evidence_ids_from_assessments(assessments, allowed_ids, status)
    if status != CapabilityStatus.unverified and not valid_ids:
        for chunk_id in judged.evidence_chunk_ids:
            if chunk_id not in allowed_ids or chunk_id in valid_ids:
                continue
            valid_ids.append(chunk_id)
    if status != CapabilityStatus.unverified and not valid_ids:
        status = CapabilityStatus.unverified
        valid_ids = []
    if status == CapabilityStatus.unverified:
        valid_ids = []
    reason = reason_from_constraint_assessments(
        assessments, status, lang, unverified_reason
    )
    if not assessments:
        reason = judged.reason.strip() or reason

    return LLMCapabilityJudgeResult(
        status=status,
        reason=reason,
        evidence_chunk_ids=valid_ids,
    )


def persist_match(
    db: Session,
    requirement: Requirement,
    judged: LLMCapabilityJudgeResult,
    retrieved: list[RetrievedChunk],
) -> None:
    match = RequirementCapabilityMatch(
        requirement_id=requirement.id,
        status=judged.status.value,
        reason=judged.reason,
        matched_category=requirement.category,
        matched_current_value=requirement.current_value,
        matched_status=requirement.status,
        matched_source_text=requirement.source_text,
    )
    db.add(match)
    db.flush()
    retrieved_by_id = {item.chunk.id: item for item in retrieved}
    for chunk_id in judged.evidence_chunk_ids:
        item = retrieved_by_id.get(chunk_id)
        if item is None:
            continue
        db.add(
            RequirementCapabilityEvidence(
                match_id=match.id,
                document_id=item.chunk.document_id,
                chunk_id=item.chunk.id,
                page_number=item.chunk.page_number,
            )
        )


def run_capability_matching(
    db: Session, customer_id: int, language: str = "zh"
) -> CapabilityMatchesResponse:
    document_count = db.query(CompanyDocument).count()
    if document_count == 0:
        raise HTTPException(
            status_code=409,
            detail="No company documents uploaded",
        )

    requirements = (
        db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .order_by(Requirement.id.asc())
        .all()
    )
    confirmed = confirmed_capability_requirements(requirements)
    documents = db.query(CompanyDocument).all()
    filenames = {document.id: document.original_filename for document in documents}
    chunks = db.query(DocumentChunk).order_by(DocumentChunk.id.asc()).all()

    pending: list[tuple[Requirement, LLMCapabilityJudgeResult, list[RetrievedChunk]]] = []
    for requirement in confirmed:
        retrieved = retrieve_chunks(requirement, chunks, filenames)
        judged = judge_requirement_capability(requirement, retrieved, language)
        pending.append((requirement, judged, retrieved))

    try:
        capability_ids = [
            requirement.id
            for requirement in requirements
            if is_capability_verifiable_category(requirement.category)
        ]
        delete_matches_for_requirement_ids(db, capability_ids)
        for requirement, judged, retrieved in pending:
            persist_match(db, requirement, judged, retrieved)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return build_capability_matches_response(db, customer_id)


def _evidence_responses(
    db: Session, match: RequirementCapabilityMatch
) -> list[CapabilityEvidenceResponse]:
    rows = (
        db.query(RequirementCapabilityEvidence)
        .filter(RequirementCapabilityEvidence.match_id == match.id)
        .order_by(RequirementCapabilityEvidence.id.asc())
        .all()
    )
    evidence: list[CapabilityEvidenceResponse] = []
    for row in rows:
        chunk = db.query(DocumentChunk).filter(DocumentChunk.id == row.chunk_id).first()
        document = (
            db.query(CompanyDocument)
            .filter(CompanyDocument.id == row.document_id)
            .first()
        )
        if chunk is None or document is None:
            continue
        evidence.append(
            CapabilityEvidenceResponse(
                evidence_id=row.id,
                document_id=document.id,
                document_filename=document.original_filename,
                page_number=chunk.page_number,
                excerpt=chunk.text,
            )
        )
    return evidence


def build_capability_matches_response(
    db: Session, customer_id: int
) -> CapabilityMatchesResponse:
    document_count = db.query(CompanyDocument).count()
    requirements = (
        db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .order_by(Requirement.id.asc())
        .all()
    )
    confirmed = confirmed_capability_requirements(requirements)
    matches_by_requirement = {
        match.requirement_id: match
        for match in db.query(RequirementCapabilityMatch)
        .filter(
            RequirementCapabilityMatch.requirement_id.in_(
                [requirement.id for requirement in confirmed] or [-1]
            )
        )
        .all()
    }

    items: list[CapabilityMatchItem] = []
    rematch_needed = False
    for requirement in confirmed:
        match = matches_by_requirement.get(requirement.id)
        if match is None or not _fingerprint_matches(requirement, match):
            rematch_needed = True
            continue
        items.append(
            CapabilityMatchItem(
                requirement_id=requirement.id,
                category=requirement.category,
                current_value=requirement.current_value,
                status=CapabilityStatus(match.status),
                reason=match.reason,
                evidence=_evidence_responses(db, match),
            )
        )

    counts = {
        CapabilityStatus.supported: 0,
        CapabilityStatus.partially_supported: 0,
        CapabilityStatus.gap: 0,
        CapabilityStatus.unverified: 0,
    }
    for item in items:
        counts[item.status] += 1

    if confirmed and not items:
        rematch_needed = True

    return CapabilityMatchesResponse(
        customer_id=customer_id,
        company_document_count=document_count,
        rematch_needed=rematch_needed or len(items) < len(confirmed),
        summary=CapabilityMatchSummary(
            confirmed_requirement_count=len(confirmed),
            supported=counts[CapabilityStatus.supported],
            partially_supported=counts[CapabilityStatus.partially_supported],
            gap=counts[CapabilityStatus.gap],
            unverified=counts[CapabilityStatus.unverified],
        ),
        matches=items,
    )
