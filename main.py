import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from openai import APIError, OpenAI
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session

from agent import ask_agent
from approved_solutions import (
    approve_solution,
    build_approved_solution_response,
    current_approved_solution,
    delete_customer_approved_solutions,
    sync_current_approved_solution_status,
)
from grounded_solution import (
    build_solution_draft_response,
    finalize_grounded_draft,
    generate_grounded_solution_with_deepseek,
    load_requirement_contexts,
)
from capability_matching import (
    build_capability_matches_response,
    delete_matches_for_requirement_ids,
    invalidate_matches_for_requirement,
    run_capability_matching,
)
from locale_util import ai_output_language_instruction, normalize_ui_language
from requirement_roles import (
    P0_CATEGORIES,
    confirmed_capability_requirements,
    evaluate_solution_readiness,
)
from database import get_db, init_db
from solution_brief import (
    assemble_solution_brief,
    content_disposition,
    render_solution_brief_pdf,
    solution_brief_filename,
)
from documents import (
    create_document_from_upload,
    delete_document,
    get_document_detail,
    list_documents,
)
from models import Customer, Requirement, RequirementHistory
from requirement_reconciliation import (
    current_requirements_for_prompt,
    p0_categories_without_current_requirement,
    sanitize_extracted_requirements,
)
from requirement_traces import attach_capability_component_traces
from schemas import (
    AgentAskRequest,
    AgentAskResponse,
    ApproveSolutionRequest,
    ApprovedSolutionResponse,
    BlockingGap,
    CapabilityMatchesResponse,
    CustomerCreate,
    CustomerDeleteResponse,
    CustomerResponse,
    DashboardMetricsResponse,
    DocumentDeleteResponse,
    DocumentDetailResponse,
    DocumentListItem,
    ExtractRequirementsRequest,
    ExtractRequirementsResponse,
    ExtractedRequirement,
    HealthResponse,
    LLMExtractionResult,
    NextActionResponse,
    ReadinessResponse,
    ReadinessStatus,
    SolutionReadinessStatus,
    RequirementCreate,
    RequirementHistoryResponse,
    RequirementResponse,
    RequirementStatus,
    RequirementUpdate,
    ReviewAction,
    ReviewRequirementsRequest,
    ReviewRequirementsResponse,
    SolutionDraftResponse,
)

load_dotenv(Path(__file__).resolve().parent / ".env")
init_db()

app = FastAPI(title="SolutionPilot")

NEXT_ACTION_BY_CATEGORY = {
    "Business Problem": {
        "topic": {"zh": "业务问题", "en": "business problem"},
        "action": {
            "zh": "澄清客户的核心业务问题。",
            "en": "Clarify the customer's core business problem.",
        },
        "question": {
            "zh": "你们当前最想解决的核心业务问题是什么？",
            "en": "What primary business problem are you trying to solve?",
        },
    },
    "Business Goal": {
        "topic": {"zh": "业务目标", "en": "business goal"},
        "action": {
            "zh": "澄清客户期望的业务结果。",
            "en": "Clarify the customer's desired business outcome.",
        },
        "question": {
            "zh": "怎样的可衡量结果可以定义这个项目的成功？",
            "en": "What measurable outcome would define success for this project?",
        },
    },
    "Current Environment": {
        "topic": {"zh": "当前环境", "en": "current environment"},
        "action": {
            "zh": "澄清客户当前的技术环境。",
            "en": "Clarify the customer's current technical environment.",
        },
        "question": {
            "zh": "你们环境中目前部署了哪些安全工具和平台？",
            "en": "What security tools and platforms are currently deployed in your environment?",
        },
    },
    "Technical Requirement": {
        "topic": {"zh": "技术要求", "en": "technical"},
        "action": {
            "zh": "澄清客户的技术要求。",
            "en": "Clarify the customer's technical requirements.",
        },
        "question": {
            "zh": "方案必须提供哪些具体技术能力？",
            "en": "What specific technical capabilities must the solution provide?",
        },
    },
    "Deployment": {
        "topic": {"zh": "部署", "en": "deployment"},
        "action": {
            "zh": "与客户澄清部署要求。",
            "en": "Clarify deployment requirements with the customer.",
        },
        "question": {
            "zh": "是否必须本地部署，还是可以接受云或混合部署？",
            "en": (
                "Is on-premise deployment a mandatory requirement, "
                "or are cloud/hybrid options acceptable?"
            ),
        },
    },
    "Data / Privacy": {
        "topic": {"zh": "数据隐私", "en": "data privacy"},
        "action": {
            "zh": "与客户澄清数据隐私要求。",
            "en": "Clarify data privacy requirements with the customer.",
        },
        "question": {
            "zh": "安全日志是否允许离开你们的环境进行处理？",
            "en": "Are security logs permitted to leave your environment for processing?",
        },
    },
}


def evaluate_readiness(
    customer_id: int, requirements: list[Requirement]
) -> ReadinessResponse:
    by_category: dict[str, list[Requirement]] = {}
    for requirement in requirements:
        by_category.setdefault(requirement.category, []).append(requirement)

    blocking_gaps: list[BlockingGap] = []
    for category in P0_CATEGORIES:
        items = by_category.get(category, [])
        if not items:
            blocking_gaps.append(
                BlockingGap(
                    category=category,
                    current_value=None,
                    status=RequirementStatus.missing,
                )
            )
            continue
        for requirement in items:
            if requirement.status != RequirementStatus.confirmed.value:
                blocking_gaps.append(
                    BlockingGap(
                        category=requirement.category,
                        current_value=requirement.current_value,
                        status=requirement.status,
                    )
                )

    readiness_status = (
        ReadinessStatus.ready if not blocking_gaps else ReadinessStatus.not_ready
    )
    blocking_categories = {
        gap.category for gap in blocking_gaps if gap.category in P0_CATEGORIES
    }
    p0_confirmed_count = sum(
        1 for category in P0_CATEGORIES if category not in blocking_categories
    )
    return ReadinessResponse(
        customer_id=customer_id,
        readiness_status=readiness_status,
        blocking_gap_count=len(blocking_gaps),
        blocking_gaps=blocking_gaps,
        p0_confirmed_count=p0_confirmed_count,
        p0_total=len(P0_CATEGORIES),
    )


def _join_phrases(phrases: list[str], language: str) -> str:
    if len(phrases) == 1:
        return phrases[0]
    if language == "zh":
        if len(phrases) == 2:
            return f"{phrases[0]}和{phrases[1]}"
        return "、".join(phrases[:-1]) + f"和{phrases[-1]}"
    if len(phrases) == 2:
        return f"{phrases[0]} and {phrases[1]}"
    return ", ".join(phrases[:-1]) + f", and {phrases[-1]}"


def build_next_action(
    readiness: ReadinessResponse, language: str = "zh"
) -> NextActionResponse:
    lang = normalize_ui_language(language)
    if readiness.readiness_status == ReadinessStatus.ready:
        solution_status = readiness.solution_readiness_status
        if solution_status == SolutionReadinessStatus.matching_required:
            return NextActionResponse(
                customer_id=readiness.customer_id,
                readiness_status=readiness.readiness_status,
                solution_readiness_status=solution_status,
                recommended_action=(
                    "Run or rematch company capability validation for technical, deployment, and data/privacy requirements."
                    if lang == "en"
                    else "请对公司技术、部署和数据隐私需求进行（或重新）能力匹配。"
                ),
                reason=(
                    "Customer requirements are understood, but company-document evidence has not been matched to capability-verifiable requirements."
                    if lang == "en"
                    else "客户关键需求已确认，但尚未用公司资料验证可核验的能力类需求。"
                ),
                suggested_questions=[],
            )
        if solution_status == SolutionReadinessStatus.capability_gap:
            return NextActionResponse(
                customer_id=readiness.customer_id,
                readiness_status=readiness.readiness_status,
                solution_readiness_status=solution_status,
                recommended_action=(
                    "Review explicit capability gaps and consider an alternative approach before committing to a solution."
                    if lang == "en"
                    else "请先审视明确的能力缺口，并考虑替代路径，再承诺最终方案。"
                ),
                reason=(
                    "Company documentation currently conflicts with one or more confirmed capability requirements."
                    if lang == "en"
                    else "公司资料与一项或多项已确认的能力类需求存在明确冲突。"
                ),
                suggested_questions=[],
            )
        if solution_status == SolutionReadinessStatus.validation_required:
            return NextActionResponse(
                customer_id=readiness.customer_id,
                readiness_status=readiness.readiness_status,
                solution_readiness_status=solution_status,
                recommended_action=(
                    "Validate unverified or partially supported capabilities against company documents before final solution commitment."
                    if lang == "en"
                    else "请先用公司资料核实尚未验证或部分支持的能力，再做最终方案承诺。"
                ),
                reason=(
                    "Requirement discovery is complete, but some technical, deployment, or data/privacy requirements are not fully evidenced."
                    if lang == "en"
                    else "需求发现已完成，但部分技术、部署或数据隐私要求尚未被公司资料充分证实。"
                ),
                suggested_questions=[],
            )
        return NextActionResponse(
            customer_id=readiness.customer_id,
            readiness_status=readiness.readiness_status,
            solution_readiness_status=solution_status,
            recommended_action=(
                "Proceed to solution design."
                if lang == "en"
                else "进入方案设计。"
            ),
            reason=(
                "Critical requirements are confirmed and capability-verifiable requirements are supported by company evidence."
                if lang == "en"
                else "关键需求已确认，且能力类需求均有公司资料支持。"
            ),
            suggested_questions=[],
        )

    categories: list[str] = []
    for gap in readiness.blocking_gaps:
        if gap.category not in categories:
            categories.append(gap.category)

    if len(categories) == 1:
        guidance = NEXT_ACTION_BY_CATEGORY[categories[0]]
        recommended_action = guidance["action"][lang]
        reason = (
            "This requirement directly affects solution architecture "
            "and must be confirmed before solution design."
            if lang == "en"
            else "该项需求会直接影响方案架构，必须在进入方案设计前确认。"
        )
    else:
        topics = [
            NEXT_ACTION_BY_CATEGORY[category]["topic"][lang]
            for category in categories
        ]
        joined = _join_phrases(topics, lang)
        recommended_action = (
            f"Clarify {joined} requirements with the customer."
            if lang == "en"
            else f"请与客户澄清{joined}相关需求。"
        )
        reason = (
            "These requirements directly affect solution architecture "
            "and must be confirmed before solution design."
            if lang == "en"
            else "这些需求会直接影响方案架构，必须在进入方案设计前确认。"
        )

    suggested_questions = [
        NEXT_ACTION_BY_CATEGORY[category]["question"][lang]
        for category in categories
    ]
    return NextActionResponse(
        customer_id=readiness.customer_id,
        readiness_status=readiness.readiness_status,
        solution_readiness_status=readiness.solution_readiness_status,
        recommended_action=recommended_action,
        reason=reason,
        suggested_questions=suggested_questions,
    )


def attach_solution_readiness(
    readiness: ReadinessResponse, requirements: list[Requirement], db: Session
) -> ReadinessResponse:
    matches = build_capability_matches_response(db, readiness.customer_id)
    capability_confirmed = confirmed_capability_requirements(requirements)
    readiness.solution_readiness_status = evaluate_solution_readiness(
        matches, len(capability_confirmed)
    )
    readiness.capability_requirement_count = len(capability_confirmed)
    readiness.capability_supported = matches.summary.supported
    readiness.capability_partially_supported = matches.summary.partially_supported
    readiness.capability_unverified = matches.summary.unverified
    readiness.capability_gap = matches.summary.gap
    return readiness


def load_readiness(customer_id: int, db: Session) -> ReadinessResponse:
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    requirements = (
        db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .all()
    )
    return attach_solution_readiness(
        evaluate_readiness(customer_id, requirements), requirements, db
    )


@app.get("/", response_model=HealthResponse)
def health_check():
    return {"message": "SolutionPilot API is running"}


@app.get("/dashboard/metrics", response_model=DashboardMetricsResponse)
def get_dashboard_metrics(db: Session = Depends(get_db)):
    customers = db.query(Customer).all()
    requirements = db.query(Requirement).all()
    requirements_by_customer: dict[int, list[Requirement]] = {}
    for requirement in requirements:
        requirements_by_customer.setdefault(requirement.customer_id, []).append(
            requirement
        )

    active_discovery = 0
    ready_for_solution_design = 0
    for customer in customers:
        customer_requirements = requirements_by_customer.get(customer.id, [])
        readiness = attach_solution_readiness(
            evaluate_readiness(customer.id, customer_requirements),
            customer_requirements,
            db,
        )
        if readiness.readiness_status != ReadinessStatus.ready:
            active_discovery += 1
        elif (
            readiness.solution_readiness_status == SolutionReadinessStatus.ready
        ):
            ready_for_solution_design += 1

    return DashboardMetricsResponse(
        total_customers=len(customers),
        active_discovery=active_discovery,
        ready_for_solution_design=ready_for_solution_design,
    )


@app.post("/customers", response_model=CustomerResponse)
def create_customer(customer: CustomerCreate, db: Session = Depends(get_db)):
    db_customer = Customer(
        name=customer.name,
        industry=customer.industry,
        background=customer.background,
    )
    db.add(db_customer)
    db.commit()
    db.refresh(db_customer)
    return db_customer


@app.get("/customers", response_model=list[CustomerResponse])
def list_customers(db: Session = Depends(get_db)):
    return db.query(Customer).all()


@app.get("/customers/{customer_id}", response_model=CustomerResponse)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@app.delete("/customers/{customer_id}", response_model=CustomerDeleteResponse)
def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    delete_customer_approved_solutions(db, customer_id)
    requirement_ids = [
        row.id
        for row in db.query(Requirement.id)
        .filter(Requirement.customer_id == customer_id)
        .all()
    ]
    if requirement_ids:
        delete_matches_for_requirement_ids(db, requirement_ids)
        db.query(RequirementHistory).filter(
            RequirementHistory.requirement_id.in_(requirement_ids)
        ).delete(synchronize_session=False)
    db.query(Requirement).filter(Requirement.customer_id == customer_id).delete(
        synchronize_session=False
    )
    db.delete(customer)
    db.commit()
    return CustomerDeleteResponse(customer_id=customer_id, deleted=True)


@app.post(
    "/customers/{customer_id}/requirements",
    response_model=RequirementResponse,
)
def create_requirement(
    customer_id: int,
    requirement: RequirementCreate,
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    db_requirement = Requirement(
        customer_id=customer_id,
        category=requirement.category,
        current_value=requirement.current_value,
        status=requirement.status.value,
        source_text=requirement.source_text,
    )
    db.add(db_requirement)
    sync_current_approved_solution_status(db, customer_id)
    db.commit()
    db.refresh(db_requirement)
    return db_requirement


@app.get(
    "/customers/{customer_id}/requirements",
    response_model=list[RequirementResponse],
)
def list_requirements(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return (
        db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .all()
    )


@app.get("/requirements/{requirement_id}", response_model=RequirementResponse)
def get_requirement(requirement_id: int, db: Session = Depends(get_db)):
    requirement = (
        db.query(Requirement).filter(Requirement.id == requirement_id).first()
    )
    if requirement is None:
        raise HTTPException(status_code=404, detail="Requirement not found")
    return requirement


def apply_requirement_update(
    db: Session,
    requirement: Requirement,
    current_value: str | None,
    status: str,
    source_text: str | None,
    *,
    sync_approved: bool = True,
) -> Requirement:
    latest_version = (
        db.query(func.max(RequirementHistory.version_number))
        .filter(RequirementHistory.requirement_id == requirement.id)
        .scalar()
    )
    next_version = 1 if latest_version is None else latest_version + 1

    db.add(
        RequirementHistory(
            requirement_id=requirement.id,
            version_number=next_version,
            current_value=requirement.current_value,
            status=requirement.status,
            source_text=requirement.source_text,
        )
    )
    requirement.current_value = current_value
    requirement.status = status
    requirement.source_text = source_text
    requirement.updated_at = datetime.utcnow()
    invalidate_matches_for_requirement(db, requirement.id)
    if sync_approved:
        sync_current_approved_solution_status(db, requirement.customer_id)
    return requirement


@app.patch("/requirements/{requirement_id}", response_model=RequirementResponse)
def update_requirement(
    requirement_id: int,
    payload: RequirementUpdate,
    db: Session = Depends(get_db),
):
    requirement = (
        db.query(Requirement).filter(Requirement.id == requirement_id).first()
    )
    if requirement is None:
        raise HTTPException(status_code=404, detail="Requirement not found")

    apply_requirement_update(
        db,
        requirement,
        payload.current_value,
        payload.status.value,
        payload.source_text,
    )
    db.commit()
    db.refresh(requirement)
    return requirement


@app.get(
    "/requirements/{requirement_id}/history",
    response_model=RequirementHistoryResponse,
)
def get_requirement_history(requirement_id: int, db: Session = Depends(get_db)):
    requirement = (
        db.query(Requirement).filter(Requirement.id == requirement_id).first()
    )
    if requirement is None:
        raise HTTPException(status_code=404, detail="Requirement not found")

    history = (
        db.query(RequirementHistory)
        .filter(RequirementHistory.requirement_id == requirement_id)
        .order_by(RequirementHistory.version_number.desc())
        .all()
    )
    return RequirementHistoryResponse(requirement_id=requirement_id, history=history)


@app.get(
    "/customers/{customer_id}/readiness",
    response_model=ReadinessResponse,
)
def get_readiness(customer_id: int, db: Session = Depends(get_db)):
    return load_readiness(customer_id, db)


@app.get(
    "/customers/{customer_id}/next-action",
    response_model=NextActionResponse,
)
def get_next_action(
    customer_id: int,
    language: str = Query("zh"),
    db: Session = Depends(get_db),
):
    return build_next_action(load_readiness(customer_id, db), language)


EXTRACTION_SYSTEM_PROMPT = """
You extract solution requirements from a B2B pre-sales meeting transcript.

Return JSON only in this exact shape:
{"requirements":[{"category":"string","current_value":"string","status":"string","source_text":"string","reconciliation_type":"new","matched_requirement_id":null,"reconciliation_reason":null}]}

Allowed category values:
- Business Problem
- Business Goal
- Current Environment
- Technical Requirement
- Deployment
- Data / Privacy

Category semantics:
- Current Environment = AS-IS facts about the customer today: tools/platforms currently in use, systems already deployed, current integrations, current infrastructure/topology, current operating model, current estate/site distribution, current data coverage, current organizational/security setup.
- Technical Requirement = TO-BE behavior or capability the proposed solution must provide (for example: must integrate with an existing platform, must classify/prioritize alerts, must enrich events, must support analyst investigation, must provide specific functional behavior).
- The same named product or system may appear in BOTH Current Environment and Technical Requirement. "We currently use platform X" is Current Environment. "The new solution must integrate with platform X" is Technical Requirement. These are not duplicates merely because both mention platform X.

Allowed status values:
- confirmed: the customer stated it explicitly
- uncertain: the language is tentative or ambiguous (probably, maybe, considering, likely)
- conflict: the transcript contains contradictory statements

Allowed reconciliation_type values:
- new: the candidate introduces a genuinely new requirement
- duplicate: the candidate expresses substantially the same requirement as an existing current requirement in the SAME category and does not materially change it
- update: the candidate adds, changes, narrows, expands, or corrects an existing current requirement in the SAME category
- resolve: the candidate provides sufficient information to resolve an existing uncertain current requirement in the SAME category

Reconciliation rules:
- You only RECOMMEND how a candidate relates to current requirements. You must never modify existing requirements.
- Use the provided current requirements as context. matched_requirement_id must be one of those ids, or null.
- matched_requirement_id may only refer to a current requirement whose category is identical to the candidate category.
- Do not match a Current Environment candidate to a Technical Requirement, or vice versa.
- For new: matched_requirement_id must be null and reconciliation_reason may be null.
- For duplicate, update, and resolve: matched_requirement_id is required and reconciliation_reason must be a concise explanation of the relationship.
- If the current requirements list is empty, every candidate must be reconciliation_type=new.
- Do not merge materially different requirements merely because they share a category.
- Multiple requirements in the same category are valid.
- Prefer resolve when new information is sufficient to close an existing uncertain requirement.
- Prefer duplicate when the new meeting repeats a current requirement without material change.
- Prefer update when the new meeting changes or adds material detail to a current requirement that is not merely closing uncertainty.

Extraction rules:
- Extract only requirements supported by the transcript.
- Do not invent information.
- Do not generate missing requirements.
- Do not fabricate requirements merely to fill categories or to reach six P0 categories.
- If the transcript genuinely provides no evidence for a category, omit it.
- If the transcript explicitly contains evidence for a P0 category that currently has no requirement in that category, emit a candidate for that category. Do not suppress it because related wording appears under a different category. This is especially important for Current Environment.
- source_text must be the relevant evidence copied from the transcript. Do not translate it.
- current_value is a normalized requirement statement and must follow the requested UI output language.
- Do not write explanations outside JSON.
""".strip()


def extract_requirements_with_deepseek(
    transcript: str,
    language: str = "zh",
    current_requirements: list[Requirement] | None = None,
) -> list[ExtractedRequirement]:
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="DEEPSEEK_API_KEY is not configured",
        )

    current_list = current_requirements or []
    current = current_requirements_for_prompt(current_list)
    missing_p0 = p0_categories_without_current_requirement(current_list)
    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"{ai_output_language_instruction(normalize_ui_language(language))}\n\n"
                        "CURRENT REQUIREMENTS (JSON). Use only these ids for "
                        "matched_requirement_id, and only when the category matches "
                        "the candidate:\n"
                        f"{json.dumps(current, ensure_ascii=False)}\n\n"
                        "P0 categories with no current requirement:\n"
                        f"{json.dumps(missing_p0, ensure_ascii=False)}\n"
                        "If the transcript explicitly contains evidence for any of "
                        "these missing categories, extract them as new. Do not omit "
                        "them because related wording appears in another category. "
                        "Do not invent a category that the transcript does not "
                        "support.\n\n"
                        "Extract requirements from this transcript as JSON:\n\n"
                        f"{transcript}"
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
        parsed = LLMExtractionResult.model_validate(json.loads(content))
    except (json.JSONDecodeError, ValidationError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="DeepSeek returned an invalid JSON response",
        ) from None

    return [
        ExtractedRequirement.model_validate(item.model_dump())
        for item in parsed.requirements
    ]


@app.post(
    "/customers/{customer_id}/extract-requirements",
    response_model=ExtractRequirementsResponse,
)
def extract_requirements(
    customer_id: int,
    payload: ExtractRequirementsRequest,
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    current_requirements = (
        db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .all()
    )
    extracted = extract_requirements_with_deepseek(
        payload.transcript, payload.language, current_requirements
    )
    return ExtractRequirementsResponse(
        customer_id=customer_id,
        requirements=sanitize_extracted_requirements(
            extracted, current_requirements
        ),
    )


@app.post(
    "/customers/{customer_id}/review-requirements",
    response_model=ReviewRequirementsResponse,
)
def review_requirements(
    customer_id: int,
    payload: ReviewRequirementsRequest,
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    saved: list[Requirement] = []
    created_count = 0
    updated_count = 0
    rejected_count = 0
    ignored_count = 0
    current_by_id = {
        requirement.id: requirement
        for requirement in db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .all()
    }

    create_actions = {
        ReviewAction.confirm,
        ReviewAction.keep_uncertain,
        ReviewAction.create_as_new,
        ReviewAction.edit,
    }
    update_actions = {
        ReviewAction.update_existing,
        ReviewAction.update_and_confirm,
    }

    for review in payload.reviews:
        if review.action == ReviewAction.reject:
            rejected_count += 1
            continue
        if review.action == ReviewAction.ignore:
            ignored_count += 1
            continue
        if review.action in update_actions:
            matched = current_by_id.get(review.matched_requirement_id)
            if matched is None:
                raise HTTPException(
                    status_code=400,
                    detail="matched_requirement_id is invalid for this customer",
                )
            apply_requirement_update(
                db,
                matched,
                review.current_value,
                review.status.value,
                review.source_text,
                sync_approved=False,
            )
            saved.append(matched)
            updated_count += 1
            continue
        if review.action not in create_actions:
            raise HTTPException(
                status_code=400,
                detail="Unsupported review action",
            )
        db_requirement = Requirement(
            customer_id=customer_id,
            category=review.category.value,
            current_value=review.current_value,
            status=review.status.value,
            source_text=review.source_text,
        )
        db.add(db_requirement)
        saved.append(db_requirement)
        created_count += 1

    sync_current_approved_solution_status(db, customer_id)
    db.commit()
    for requirement in saved:
        db.refresh(requirement)

    return ReviewRequirementsResponse(
        customer_id=customer_id,
        saved_requirements=saved,
        rejected_count=rejected_count,
        created_count=created_count,
        updated_count=updated_count,
        ignored_count=ignored_count,
    )


@app.post(
    "/customers/{customer_id}/solution-draft",
    response_model=SolutionDraftResponse,
)
def create_solution_draft(
    customer_id: int,
    language: str = Query("zh"),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    requirements = (
        db.query(Requirement)
        .filter(Requirement.customer_id == customer_id)
        .all()
    )
    readiness = evaluate_readiness(customer_id, requirements)
    if readiness.readiness_status != ReadinessStatus.ready:
        raise HTTPException(
            status_code=409,
            detail="Customer is not ready for solution design",
        )

    matches = build_capability_matches_response(db, customer_id)
    if matches.company_document_count == 0 or matches.rematch_needed:
        raise HTTPException(
            status_code=409,
            detail="Capability matching is required before grounded solution generation",
        )

    contexts = load_requirement_contexts(db, requirements)
    capability_confirmed = confirmed_capability_requirements(requirements)
    if len(contexts) != len(capability_confirmed):
        raise HTTPException(
            status_code=409,
            detail="Capability matching is required before grounded solution generation",
        )

    draft = generate_grounded_solution_with_deepseek(
        customer, requirements, contexts, language
    )
    components = finalize_grounded_draft(
        draft, requirements, contexts, language
    )
    traces = attach_capability_component_traces(
        draft.requirement_traces, requirements, components
    )
    return build_solution_draft_response(
        customer_id, draft.solution_objective, components, traces
    )


@app.post(
    "/customers/{customer_id}/solutions/approve",
    response_model=ApprovedSolutionResponse,
)
def approve_customer_solution(
    customer_id: int,
    payload: ApproveSolutionRequest,
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return approve_solution(db, customer_id, payload)


@app.get(
    "/customers/{customer_id}/solution",
    response_model=ApprovedSolutionResponse,
)
def get_customer_solution(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    solution = current_approved_solution(db, customer_id)
    if solution is None:
        raise HTTPException(status_code=404, detail="Approved solution not found")
    return build_approved_solution_response(db, solution, persist_status=True)


@app.get("/customers/{customer_id}/solution/export")
def export_customer_solution(
    customer_id: int,
    language: str = Query("zh"),
    db: Session = Depends(get_db),
):
    brief = assemble_solution_brief(db, customer_id, language)
    pdf_bytes = render_solution_brief_pdf(brief)
    filename = solution_brief_filename(brief.customer_name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": content_disposition(filename)},
    )


@app.post(
    "/customers/{customer_id}/capability-matches",
    response_model=CapabilityMatchesResponse,
)
def create_capability_matches(
    customer_id: int,
    language: str = Query("zh"),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return run_capability_matching(db, customer_id, language)


@app.get(
    "/customers/{customer_id}/capability-matches",
    response_model=CapabilityMatchesResponse,
)
def get_capability_matches(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return build_capability_matches_response(db, customer_id)


@app.post(
    "/customers/{customer_id}/agent",
    response_model=AgentAskResponse,
)
def customer_agent(
    customer_id: int,
    payload: AgentAskRequest,
    db: Session = Depends(get_db),
):
    try:
        return ask_agent(
            db,
            customer_id,
            payload.message,
            payload.recent_messages,
            payload.language,
        )
    except Exception:
        db.rollback()
        raise


@app.post("/documents", response_model=DocumentListItem)
def upload_company_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    return create_document_from_upload(db, file)


@app.get("/documents", response_model=list[DocumentListItem])
def list_company_documents(db: Session = Depends(get_db)):
    return list_documents(db)


@app.get("/documents/{document_id}", response_model=DocumentDetailResponse)
def get_company_document(document_id: int, db: Session = Depends(get_db)):
    return get_document_detail(db, document_id)


@app.delete("/documents/{document_id}", response_model=DocumentDeleteResponse)
def delete_company_document(document_id: int, db: Session = Depends(get_db)):
    return delete_document(db, document_id)
