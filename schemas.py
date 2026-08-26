from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class HealthResponse(BaseModel):
    message: str


class DashboardMetricsResponse(BaseModel):
    total_customers: int
    active_discovery: int
    ready_for_solution_design: int


class CustomerCreate(BaseModel):
    name: str
    industry: str | None = None
    background: str | None = None


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    industry: str | None
    background: str | None
    created_at: datetime
    updated_at: datetime


class CustomerDeleteResponse(BaseModel):
    customer_id: int
    deleted: bool


class RequirementStatus(str, Enum):
    confirmed = "confirmed"
    uncertain = "uncertain"
    missing = "missing"
    conflict = "conflict"


class RequirementCreate(BaseModel):
    category: str
    current_value: str | None = None
    status: RequirementStatus
    source_text: str | None = None


class RequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    category: str
    current_value: str | None
    status: RequirementStatus
    source_text: str | None
    created_at: datetime
    updated_at: datetime


class RequirementUpdate(BaseModel):
    current_value: str | None = None
    status: RequirementStatus
    source_text: str | None = None


class RequirementHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version_number: int
    current_value: str | None
    status: RequirementStatus
    source_text: str | None
    created_at: datetime


class RequirementHistoryResponse(BaseModel):
    requirement_id: int
    history: list[RequirementHistoryItem]


class ReadinessStatus(str, Enum):
    ready = "ready"
    not_ready = "not_ready"


class SolutionReadinessStatus(str, Enum):
    ready = "ready"
    validation_required = "validation_required"
    capability_gap = "capability_gap"
    matching_required = "matching_required"


class BlockingGap(BaseModel):
    category: str
    current_value: str | None
    status: RequirementStatus


class ReadinessResponse(BaseModel):
    customer_id: int
    readiness_status: ReadinessStatus
    blocking_gap_count: int
    blocking_gaps: list[BlockingGap]
    p0_confirmed_count: int = 0
    p0_total: int = 6
    solution_readiness_status: SolutionReadinessStatus = (
        SolutionReadinessStatus.matching_required
    )
    capability_requirement_count: int = 0
    capability_supported: int = 0
    capability_partially_supported: int = 0
    capability_unverified: int = 0
    capability_gap: int = 0


class NextActionResponse(BaseModel):
    customer_id: int
    readiness_status: ReadinessStatus
    solution_readiness_status: SolutionReadinessStatus | None = None
    recommended_action: str
    reason: str
    suggested_questions: list[str]


class ExtractionCategory(str, Enum):
    business_problem = "Business Problem"
    business_goal = "Business Goal"
    current_environment = "Current Environment"
    technical_requirement = "Technical Requirement"
    deployment = "Deployment"
    data_privacy = "Data / Privacy"


class ExtractionStatus(str, Enum):
    confirmed = "confirmed"
    uncertain = "uncertain"
    conflict = "conflict"


class ExtractRequirementsRequest(BaseModel):
    transcript: str
    language: str = "zh"


class ReconciliationType(str, Enum):
    new = "new"
    duplicate = "duplicate"
    update = "update"
    resolve = "resolve"


class MatchedCurrentRequirement(BaseModel):
    id: int
    category: str
    current_value: str | None
    status: str
    source_text: str | None


class ExtractedRequirement(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: ExtractionCategory
    current_value: str
    status: ExtractionStatus
    source_text: str
    reconciliation_type: ReconciliationType = ReconciliationType.new
    matched_requirement_id: int | None = None
    reconciliation_reason: str | None = None
    matched_requirement: MatchedCurrentRequirement | None = None

    @field_validator("reconciliation_type", mode="before")
    @classmethod
    def normalize_reconciliation_type(cls, value):
        if value is None or value == "":
            return ReconciliationType.new
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("matched_requirement_id", mode="before")
    @classmethod
    def coerce_matched_requirement_id(cls, value):
        if value is None or value == "" or value == "null":
            return None
        return int(value)


class LLMExtractedRequirement(BaseModel):
    model_config = ConfigDict(extra="ignore")

    category: ExtractionCategory
    current_value: str
    status: ExtractionStatus
    source_text: str
    reconciliation_type: ReconciliationType = ReconciliationType.new
    matched_requirement_id: int | None = None
    reconciliation_reason: str | None = None

    @field_validator("reconciliation_type", mode="before")
    @classmethod
    def normalize_reconciliation_type(cls, value):
        if value is None or value == "":
            return ReconciliationType.new
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("matched_requirement_id", mode="before")
    @classmethod
    def coerce_matched_requirement_id(cls, value):
        if value is None or value == "" or value == "null":
            return None
        return int(value)


class ExtractRequirementsResponse(BaseModel):
    customer_id: int
    requirements: list[ExtractedRequirement]


class LLMExtractionResult(BaseModel):
    requirements: list[LLMExtractedRequirement]


class ReviewAction(str, Enum):
    confirm = "confirm"
    edit = "edit"
    reject = "reject"
    keep_uncertain = "keep_uncertain"
    ignore = "ignore"
    update_existing = "update_existing"
    update_and_confirm = "update_and_confirm"
    create_as_new = "create_as_new"


class RequirementReview(BaseModel):
    action: ReviewAction
    category: ExtractionCategory
    current_value: str
    status: ExtractionStatus
    source_text: str
    matched_requirement_id: int | None = None

    @field_validator("matched_requirement_id", mode="before")
    @classmethod
    def coerce_matched_requirement_id(cls, value):
        if value is None or value == "" or value == "null":
            return None
        return int(value)

    @model_validator(mode="after")
    def validate_action_status(self):
        if (
            self.action == ReviewAction.confirm
            and self.status != ExtractionStatus.confirmed
        ):
            raise ValueError("confirm action must use status confirmed")
        if (
            self.action == ReviewAction.keep_uncertain
            and self.status != ExtractionStatus.uncertain
        ):
            raise ValueError("keep_uncertain action must use status uncertain")
        if (
            self.action == ReviewAction.update_and_confirm
            and self.status != ExtractionStatus.confirmed
        ):
            raise ValueError("update_and_confirm action must use status confirmed")
        if self.action in (
            ReviewAction.update_existing,
            ReviewAction.update_and_confirm,
        ) and self.matched_requirement_id is None:
            raise ValueError("update actions require matched_requirement_id")
        return self


class ReviewRequirementsRequest(BaseModel):
    reviews: list[RequirementReview]


class ReviewRequirementsResponse(BaseModel):
    customer_id: int
    saved_requirements: list[RequirementResponse]
    rejected_count: int
    created_count: int = 0
    updated_count: int = 0
    ignored_count: int = 0


class GroundingType(str, Enum):
    grounded = "grounded"
    partially_grounded = "partially_grounded"
    validation_required = "validation_required"
    capability_gap = "capability_gap"


class CompanyEvidenceRef(BaseModel):
    evidence_id: int | None = None
    document_id: int
    document_filename: str
    page_number: int | None
    excerpt: str


class SolutionTraceVia(str, Enum):
    objective = "objective"
    component = "component"


class RequirementTrace(BaseModel):
    requirement_id: int
    via: SolutionTraceVia
    component_index: int | None = None

    @field_validator("component_index", mode="before")
    @classmethod
    def empty_index_to_none(cls, value):
        if value == "" or value == "null":
            return None
        return value


class SolutionComponentDraft(BaseModel):
    name: str
    description: str
    why_recommended: str
    requirement_ids: list[int] = Field(min_length=1)
    grounding_type: GroundingType = GroundingType.grounded
    unresolved_note: str | None = None
    evidence_ids: list[int] = Field(default_factory=list)
    company_evidence: list[CompanyEvidenceRef] = Field(default_factory=list)

    @field_validator("name", "description", "why_recommended")
    @classmethod
    def not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class LLMSolutionComponent(BaseModel):
    name: str
    description: str
    why_recommended: str
    requirement_ids: list[int] = Field(min_length=1)
    grounding_type: GroundingType = GroundingType.grounded
    unresolved_note: str | None = None
    evidence_ids: list[int] = Field(default_factory=list)

    @field_validator("name", "description", "why_recommended")
    @classmethod
    def not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class LLMSolutionDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    solution_objective: str
    components: list[LLMSolutionComponent] = Field(min_length=1)
    requirement_traces: list[RequirementTrace] = Field(default_factory=list)

    @field_validator("requirement_traces", mode="before")
    @classmethod
    def keep_parseable_traces(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            return []
        kept = []
        for item in value:
            if isinstance(item, RequirementTrace):
                kept.append(item)
                continue
            if not isinstance(item, dict):
                continue
            if item.get("via") not in ("objective", "component"):
                continue
            try:
                int(item.get("requirement_id"))
            except (TypeError, ValueError):
                continue
            kept.append(item)
        return kept

    @field_validator("solution_objective")
    @classmethod
    def objective_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class SolutionDraftResponse(BaseModel):
    customer_id: int
    solution_objective: str
    components: list[SolutionComponentDraft]
    requirement_traces: list[RequirementTrace] = Field(default_factory=list)


class ComponentReviewState(str, Enum):
    accepted = "accepted"
    edited = "edited"


class ApproveSolutionComponent(BaseModel):
    name: str
    description: str
    why_recommended: str = ""
    review_state: ComponentReviewState
    requirement_ids: list[int] = Field(min_length=1)
    grounding_type: GroundingType = GroundingType.grounded
    unresolved_note: str | None = None
    evidence_ids: list[int] = Field(default_factory=list)

    @field_validator("name", "description")
    @classmethod
    def required_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class ApproveSolutionRequest(BaseModel):
    solution_objective: str
    components: list[ApproveSolutionComponent] = Field(min_length=1)
    requirement_traces: list[RequirementTrace] = Field(default_factory=list)

    @field_validator("solution_objective")
    @classmethod
    def objective_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class ApprovedSolutionStatus(str, Enum):
    approved = "approved"
    needs_review = "needs_review"


class ApprovedSolutionComponentResponse(BaseModel):
    id: int
    name: str
    description: str
    why_recommended: str
    review_state: str
    sort_order: int
    requirement_ids: list[int]
    grounding_type: GroundingType = GroundingType.grounded
    unresolved_note: str | None = None
    company_evidence: list[CompanyEvidenceRef] = Field(default_factory=list)


class ApprovedRequirementSnapshotResponse(BaseModel):
    requirement_id: int
    category: str
    current_value: str | None
    status: str
    source_text: str | None


class RequirementChangeResponse(BaseModel):
    requirement_id: int | None
    category: str
    snapshot_category: str | None
    snapshot_current_value: str | None
    snapshot_status: str | None
    snapshot_source_text: str | None
    current_category: str | None
    current_value: str | None
    current_status: str | None
    current_source_text: str | None


class AffectedComponentResponse(BaseModel):
    id: int
    name: str


class ApprovedSolutionResponse(BaseModel):
    id: int
    customer_id: int
    solution_objective: str
    status: ApprovedSolutionStatus
    is_current: bool
    approved_at: datetime
    grounding_stale: bool = False
    unresolved_validation_count: int = 0
    capability_gap_count: int = 0
    components: list[ApprovedSolutionComponentResponse]
    snapshots: list[ApprovedRequirementSnapshotResponse]
    changes: list[RequirementChangeResponse]
    affected_components: list[AffectedComponentResponse]
    covered_requirements: int
    total_requirements: int
    covered_categories: int
    requirement_traces: list[RequirementTrace] = Field(default_factory=list)
    traces_recorded: bool = False


class DocumentExtractionStatus(str, Enum):
    parsed = "parsed"
    failed = "failed"


class DocumentListItem(BaseModel):
    id: int
    original_filename: str
    file_size: int
    page_count: int | None
    extraction_status: DocumentExtractionStatus
    chunk_count: int
    created_at: datetime


class DocumentChunkResponse(BaseModel):
    chunk_index: int
    page_number: int | None
    text: str


class DocumentDetailResponse(DocumentListItem):
    chunks: list[DocumentChunkResponse]


class DocumentDeleteResponse(BaseModel):
    document_id: int
    deleted: bool


class CapabilityStatus(str, Enum):
    supported = "supported"
    partially_supported = "partially_supported"
    gap = "gap"
    unverified = "unverified"


class LLMCapabilityJudgeResult(BaseModel):
    status: CapabilityStatus
    reason: str
    evidence_chunk_ids: list[int] = Field(default_factory=list)


class CapabilityEvidenceResponse(BaseModel):
    evidence_id: int
    document_id: int
    document_filename: str
    page_number: int | None
    excerpt: str


class CapabilityMatchItem(BaseModel):
    requirement_id: int
    category: str
    current_value: str | None
    status: CapabilityStatus
    reason: str
    evidence: list[CapabilityEvidenceResponse]


class CapabilityMatchSummary(BaseModel):
    confirmed_requirement_count: int
    supported: int
    partially_supported: int
    gap: int
    unverified: int


class CapabilityMatchesResponse(BaseModel):
    customer_id: int
    company_document_count: int
    rematch_needed: bool
    summary: CapabilityMatchSummary
    matches: list[CapabilityMatchItem]


class AgentChatMessage(BaseModel):
    role: str
    content: str

    @field_validator("role")
    @classmethod
    def role_allowed(cls, value: str) -> str:
        if value not in {"user", "assistant"}:
            raise ValueError("invalid role")
        return value

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped[:2000]


class AgentAskRequest(BaseModel):
    message: str
    recent_messages: list[AgentChatMessage] = Field(default_factory=list)
    language: str = "zh"

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped[:4000]


class AgentReference(BaseModel):
    kind: str
    document_filename: str | None = None
    page_number: int | None = None
    excerpt: str
    label: str | None = None


class AgentSuggestedAction(BaseModel):
    type: str
    label: str


class AgentAskResponse(BaseModel):
    answer: str
    suggested_actions: list[AgentSuggestedAction] = Field(default_factory=list)
    references: list[AgentReference] = Field(default_factory=list)
