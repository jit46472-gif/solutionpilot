from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import (
    ApprovedSolution,
    ApprovedSolutionComponent,
    ApprovedSolutionComponentEvidence,
    ApprovedSolutionComponentRequirement,
    ApprovedSolutionRequirementSnapshot,
    ApprovedSolutionRequirementTrace,
    CompanyDocument,
    DocumentChunk,
    Requirement,
)
from requirement_roles import confirmed_capability_requirements
from requirement_traces import attach_capability_component_traces
from schemas import (
    AffectedComponentResponse,
    ApprovedRequirementSnapshotResponse,
    ApprovedSolutionComponentResponse,
    ApprovedSolutionResponse,
    ApprovedSolutionStatus,
    ApproveSolutionRequest,
    CompanyEvidenceRef,
    GroundingType,
    RequirementChangeResponse,
    RequirementTrace,
    SolutionTraceVia,
)

P0_CATEGORIES = [
    "Business Problem",
    "Business Goal",
    "Current Environment",
    "Technical Requirement",
    "Deployment",
    "Data / Privacy",
]


def _norm(value: str | None) -> str:
    return (value or "").strip()


def compute_mapping_coverage(
    requirement_id_groups: list[list[int]],
    requirements: list[Requirement],
) -> tuple[int, int, int]:
    linked = {item for group in requirement_id_groups for item in group}
    current_ids = {requirement.id for requirement in requirements}
    covered_requirements = len(linked & current_ids)
    covered_categories = sum(
        1
        for category in P0_CATEGORIES
        if any(
            requirement.category == category and requirement.id in linked
            for requirement in requirements
        )
    )
    return covered_requirements, len(requirements), covered_categories


def current_approved_solution(
    db: Session, customer_id: int
) -> ApprovedSolution | None:
    return (
        db.query(ApprovedSolution)
        .filter(
            ApprovedSolution.customer_id == customer_id,
            ApprovedSolution.is_current.is_(True),
        )
        .order_by(ApprovedSolution.approved_at.desc())
        .first()
    )


def detect_requirement_changes(
    snapshots: list[ApprovedSolutionRequirementSnapshot],
    requirements: list[Requirement],
) -> list[RequirementChangeResponse]:
    current_by_id = {requirement.id: requirement for requirement in requirements}
    snapshot_by_id = {snapshot.requirement_id: snapshot for snapshot in snapshots}
    changes: list[RequirementChangeResponse] = []

    for snapshot in snapshots:
        current = current_by_id.get(snapshot.requirement_id)
        if current is None:
            changes.append(
                RequirementChangeResponse(
                    requirement_id=snapshot.requirement_id,
                    category=snapshot.category,
                    snapshot_category=snapshot.category,
                    snapshot_current_value=snapshot.current_value,
                    snapshot_status=snapshot.status,
                    snapshot_source_text=snapshot.source_text,
                    current_category=None,
                    current_value=None,
                    current_status=None,
                    current_source_text=None,
                )
            )
            continue
        if (
            current.category != snapshot.category
            or _norm(current.current_value) != _norm(snapshot.current_value)
            or current.status != snapshot.status
            or _norm(current.source_text) != _norm(snapshot.source_text)
        ):
            changes.append(
                RequirementChangeResponse(
                    requirement_id=current.id,
                    category=current.category,
                    snapshot_category=snapshot.category,
                    snapshot_current_value=snapshot.current_value,
                    snapshot_status=snapshot.status,
                    snapshot_source_text=snapshot.source_text,
                    current_category=current.category,
                    current_value=current.current_value,
                    current_status=current.status,
                    current_source_text=current.source_text,
                )
            )

    for requirement in requirements:
        if requirement.id in snapshot_by_id:
            continue
        changes.append(
            RequirementChangeResponse(
                requirement_id=requirement.id,
                category=requirement.category,
                snapshot_category=None,
                snapshot_current_value=None,
                snapshot_status=None,
                snapshot_source_text=None,
                current_category=requirement.category,
                current_value=requirement.current_value,
                current_status=requirement.status,
                current_source_text=requirement.source_text,
            )
        )
    return changes


def load_component_evidence(
    db: Session, component_ids: list[int]
) -> dict[int, list[CompanyEvidenceRef]]:
    mapping: dict[int, list[CompanyEvidenceRef]] = {
        component_id: [] for component_id in component_ids
    }
    if not component_ids:
        return mapping
    rows = (
        db.query(ApprovedSolutionComponentEvidence)
        .filter(ApprovedSolutionComponentEvidence.component_id.in_(component_ids))
        .order_by(ApprovedSolutionComponentEvidence.id.asc())
        .all()
    )
    for row in rows:
        chunk = db.query(DocumentChunk).filter(DocumentChunk.id == row.chunk_id).first()
        document = (
            db.query(CompanyDocument)
            .filter(CompanyDocument.id == row.document_id)
            .first()
        )
        if chunk is None or document is None:
            continue
        mapping.setdefault(row.component_id, []).append(
            CompanyEvidenceRef(
                document_id=document.id,
                document_filename=document.original_filename,
                page_number=chunk.page_number,
                excerpt=chunk.text,
            )
        )
    return mapping


def grounding_counts(
    components: list[ApprovedSolutionComponent],
) -> tuple[int, int]:
    validation = 0
    gaps = 0
    for component in components:
        grounding = getattr(component, "grounding_type", None) or GroundingType.grounded.value
        if grounding == GroundingType.validation_required.value:
            validation += 1
        elif grounding == GroundingType.capability_gap.value:
            gaps += 1
    return validation, gaps


def load_component_requirement_ids(
    db: Session, component_ids: list[int]
) -> dict[int, list[int]]:
    mapping: dict[int, list[int]] = {component_id: [] for component_id in component_ids}
    if not component_ids:
        return mapping
    rows = (
        db.query(ApprovedSolutionComponentRequirement)
        .filter(ApprovedSolutionComponentRequirement.component_id.in_(component_ids))
        .all()
    )
    for row in rows:
        mapping.setdefault(row.component_id, []).append(row.requirement_id)
    return mapping


def build_approved_solution_response(
    db: Session, solution: ApprovedSolution, persist_status: bool = False
) -> ApprovedSolutionResponse:
    requirements = (
        db.query(Requirement)
        .filter(Requirement.customer_id == solution.customer_id)
        .all()
    )
    components = (
        db.query(ApprovedSolutionComponent)
        .filter(ApprovedSolutionComponent.approved_solution_id == solution.id)
        .order_by(ApprovedSolutionComponent.sort_order.asc())
        .all()
    )
    snapshots = (
        db.query(ApprovedSolutionRequirementSnapshot)
        .filter(ApprovedSolutionRequirementSnapshot.approved_solution_id == solution.id)
        .all()
    )
    component_ids = [component.id for component in components]
    requirement_ids_by_component = load_component_requirement_ids(db, component_ids)
    evidence_by_component = load_component_evidence(db, component_ids)
    validation_count, gap_count = grounding_counts(components)
    changes = detect_requirement_changes(snapshots, requirements)
    if changes and solution.status == ApprovedSolutionStatus.approved.value:
        solution.status = ApprovedSolutionStatus.needs_review.value
        solution.updated_at = datetime.utcnow()
        if persist_status:
            db.add(solution)
            db.commit()
            db.refresh(solution)

    changed_ids = {
        change.requirement_id
        for change in changes
        if change.requirement_id is not None
    }
    affected = [
        AffectedComponentResponse(id=component.id, name=component.name)
        for component in components
        if changed_ids.intersection(requirement_ids_by_component.get(component.id, []))
    ]
    covered_requirements, total_requirements, covered_categories = (
        compute_mapping_coverage(
            list(requirement_ids_by_component.values()), requirements
        )
    )
    trace_rows = (
        db.query(ApprovedSolutionRequirementTrace)
        .filter(ApprovedSolutionRequirementTrace.approved_solution_id == solution.id)
        .all()
    )
    traces = []
    for row in trace_rows:
        try:
            traces.append(
                RequirementTrace(
                    requirement_id=row.requirement_id,
                    via=SolutionTraceVia(row.via),
                    component_index=row.component_index,
                )
            )
        except ValueError:
            continue
    traces_recorded = len(trace_rows) > 0
    return ApprovedSolutionResponse(
        id=solution.id,
        customer_id=solution.customer_id,
        solution_objective=solution.solution_objective,
        status=ApprovedSolutionStatus(solution.status),
        is_current=solution.is_current,
        approved_at=solution.approved_at,
        grounding_stale=bool(getattr(solution, "grounding_stale", False)),
        unresolved_validation_count=validation_count,
        capability_gap_count=gap_count,
        components=[
            ApprovedSolutionComponentResponse(
                id=component.id,
                name=component.name,
                description=component.description,
                why_recommended=component.why_recommended,
                review_state=component.review_state,
                sort_order=component.sort_order,
                requirement_ids=requirement_ids_by_component.get(component.id, []),
                grounding_type=GroundingType(
                    getattr(component, "grounding_type", None) or GroundingType.grounded.value
                ),
                unresolved_note=getattr(component, "unresolved_note", None),
                company_evidence=evidence_by_component.get(component.id, []),
            )
            for component in components
        ],
        snapshots=[
            ApprovedRequirementSnapshotResponse(
                requirement_id=snapshot.requirement_id,
                category=snapshot.category,
                current_value=snapshot.current_value,
                status=snapshot.status,
                source_text=snapshot.source_text,
            )
            for snapshot in snapshots
        ],
        changes=changes if solution.status == ApprovedSolutionStatus.needs_review.value else [],
        affected_components=affected
        if solution.status == ApprovedSolutionStatus.needs_review.value
        else [],
        covered_requirements=covered_requirements,
        total_requirements=total_requirements,
        covered_categories=covered_categories,
        requirement_traces=traces,
        traces_recorded=traces_recorded,
    )


def sync_current_approved_solution_status(db: Session, customer_id: int) -> None:
    solution = current_approved_solution(db, customer_id)
    if solution is None or solution.status != ApprovedSolutionStatus.approved.value:
        return
    requirements = (
        db.query(Requirement).filter(Requirement.customer_id == customer_id).all()
    )
    snapshots = (
        db.query(ApprovedSolutionRequirementSnapshot)
        .filter(ApprovedSolutionRequirementSnapshot.approved_solution_id == solution.id)
        .all()
    )
    if detect_requirement_changes(snapshots, requirements):
        solution.status = ApprovedSolutionStatus.needs_review.value
        solution.updated_at = datetime.utcnow()


def delete_customer_approved_solutions(db: Session, customer_id: int) -> None:
    solutions = (
        db.query(ApprovedSolution)
        .filter(ApprovedSolution.customer_id == customer_id)
        .all()
    )
    solution_ids = [solution.id for solution in solutions]
    if not solution_ids:
        return
    component_ids = [
        row.id
        for row in db.query(ApprovedSolutionComponent.id)
        .filter(ApprovedSolutionComponent.approved_solution_id.in_(solution_ids))
        .all()
    ]
    if component_ids:
        db.query(ApprovedSolutionComponentEvidence).filter(
            ApprovedSolutionComponentEvidence.component_id.in_(component_ids)
        ).delete(synchronize_session=False)
        db.query(ApprovedSolutionComponentRequirement).filter(
            ApprovedSolutionComponentRequirement.component_id.in_(component_ids)
        ).delete(synchronize_session=False)
    db.query(ApprovedSolutionRequirementSnapshot).filter(
        ApprovedSolutionRequirementSnapshot.approved_solution_id.in_(solution_ids)
    ).delete(synchronize_session=False)
    db.query(ApprovedSolutionRequirementTrace).filter(
        ApprovedSolutionRequirementTrace.approved_solution_id.in_(solution_ids)
    ).delete(synchronize_session=False)
    db.query(ApprovedSolutionComponent).filter(
        ApprovedSolutionComponent.approved_solution_id.in_(solution_ids)
    ).delete(synchronize_session=False)
    db.query(ApprovedSolution).filter(
        ApprovedSolution.customer_id == customer_id
    ).delete(synchronize_session=False)


def invalidate_solution_grounding_for_document(db: Session, document_id: int) -> None:
    evidence_rows = (
        db.query(ApprovedSolutionComponentEvidence)
        .filter(ApprovedSolutionComponentEvidence.document_id == document_id)
        .all()
    )
    component_ids = {row.component_id for row in evidence_rows}
    if not component_ids:
        db.query(ApprovedSolutionComponentEvidence).filter(
            ApprovedSolutionComponentEvidence.document_id == document_id
        ).delete(synchronize_session=False)
        return
    solution_ids = {
        row.approved_solution_id
        for row in db.query(ApprovedSolutionComponent)
        .filter(ApprovedSolutionComponent.id.in_(component_ids))
        .all()
    }
    db.query(ApprovedSolutionComponentEvidence).filter(
        ApprovedSolutionComponentEvidence.document_id == document_id
    ).delete(synchronize_session=False)
    if not solution_ids:
        return
    now = datetime.utcnow()
    solutions = (
        db.query(ApprovedSolution).filter(ApprovedSolution.id.in_(solution_ids)).all()
    )
    for solution in solutions:
        if not solution.is_current:
            continue
        solution.status = ApprovedSolutionStatus.needs_review.value
        solution.grounding_stale = True
        solution.updated_at = now


def approve_solution(
    db: Session, customer_id: int, payload: ApproveSolutionRequest
) -> ApprovedSolutionResponse:
    requirements = (
        db.query(Requirement).filter(Requirement.customer_id == customer_id).all()
    )
    current_ids = {requirement.id for requirement in requirements}
    mapped_groups = [component.requirement_ids for component in payload.components]
    mapped_ids = {item for group in mapped_groups for item in group}
    invalid_ids = sorted(mapped_ids - current_ids)
    if invalid_ids:
        raise HTTPException(
            status_code=400,
            detail="Invalid requirement references",
        )

    capability_confirmed = confirmed_capability_requirements(requirements)
    missing_capability = [
        requirement.id
        for requirement in capability_confirmed
        if requirement.id not in mapped_ids
    ]
    if missing_capability or not capability_confirmed:
        raise HTTPException(
            status_code=400,
            detail="Solution does not map all capability-verifiable requirements",
        )

    traces = attach_capability_component_traces(
        payload.requirement_traces, requirements, payload.components
    )
    traced_ids = {trace.requirement_id for trace in traces}
    confirmed = [
        requirement
        for requirement in requirements
        if requirement.status == "confirmed"
    ]
    if not confirmed or any(requirement.id not in traced_ids for requirement in confirmed):
        raise HTTPException(
            status_code=400,
            detail="Solution does not address all current confirmed requirements",
        )

    covered_requirements, total_requirements, covered_categories = (
        compute_mapping_coverage(mapped_groups, requirements)
    )

    existing = (
        db.query(ApprovedSolution)
        .filter(
            ApprovedSolution.customer_id == customer_id,
            ApprovedSolution.is_current.is_(True),
        )
        .all()
    )
    now = datetime.utcnow()
    for solution in existing:
        solution.is_current = False
        solution.updated_at = now

    approved = ApprovedSolution(
        customer_id=customer_id,
        solution_objective=payload.solution_objective,
        status=ApprovedSolutionStatus.approved.value,
        is_current=True,
        approved_at=now,
        grounding_stale=False,
    )
    db.add(approved)
    db.flush()

    from grounded_solution import (
        coerce_grounded_component,
        load_requirement_contexts,
    )
    from schemas import LLMSolutionComponent

    contexts = load_requirement_contexts(db, requirements)
    evidence_catalog = {
        item.evidence_id: item
        for context in contexts.values()
        for item in context.evidence
    }
    for index, component in enumerate(payload.components):
        grounded = coerce_grounded_component(
            LLMSolutionComponent(
                name=component.name,
                description=component.description,
                why_recommended=component.why_recommended,
                requirement_ids=component.requirement_ids,
                grounding_type=component.grounding_type,
                unresolved_note=component.unresolved_note,
                evidence_ids=component.evidence_ids,
            ),
            requirements,
            contexts,
        )
        db_component = ApprovedSolutionComponent(
            approved_solution_id=approved.id,
            name=grounded.name,
            description=grounded.description,
            why_recommended=grounded.why_recommended,
            review_state=component.review_state.value,
            sort_order=index,
            grounding_type=grounded.grounding_type.value,
            unresolved_note=grounded.unresolved_note,
        )
        db.add(db_component)
        db.flush()
        for requirement_id in dict.fromkeys(grounded.requirement_ids):
            db.add(
                ApprovedSolutionComponentRequirement(
                    component_id=db_component.id,
                    requirement_id=requirement_id,
                )
            )
        for evidence_id in grounded.evidence_ids:
            item = evidence_catalog.get(evidence_id)
            if item is None:
                continue
            db.add(
                ApprovedSolutionComponentEvidence(
                    component_id=db_component.id,
                    document_id=item.document_id,
                    chunk_id=item.chunk_id,
                    page_number=item.page_number,
                )
            )

    for requirement in requirements:
        db.add(
            ApprovedSolutionRequirementSnapshot(
                approved_solution_id=approved.id,
                requirement_id=requirement.id,
                category=requirement.category,
                current_value=requirement.current_value,
                status=requirement.status,
                source_text=requirement.source_text,
            )
        )

    for trace in traces:
        db.add(
            ApprovedSolutionRequirementTrace(
                approved_solution_id=approved.id,
                requirement_id=trace.requirement_id,
                via=trace.via.value,
                component_index=trace.component_index,
            )
        )

    db.commit()
    db.refresh(approved)
    return build_approved_solution_response(db, approved)
