export type DashboardMetrics = {
  total_customers: number
  active_discovery: number
  ready_for_solution_design: number
}

export type Customer = {
  id: number
  name: string
  industry: string | null
  background: string | null
  created_at: string
  updated_at: string
}

export type CustomerCreate = {
  name: string
  industry?: string | null
  background?: string | null
}

export type NavId = 'dashboard' | 'customers' | 'documents'

export type RequirementStatus =
  | 'confirmed'
  | 'uncertain'
  | 'missing'
  | 'conflict'

export type Requirement = {
  id: number
  customer_id: number
  category: string
  current_value: string | null
  status: RequirementStatus | string
  source_text: string | null
  created_at: string
  updated_at: string
}

export type BlockingGap = {
  category: string
  current_value: string | null
  status: RequirementStatus | string
}

export type SolutionReadinessStatus =
  | 'ready'
  | 'validation_required'
  | 'capability_gap'
  | 'matching_required'

export type Readiness = {
  customer_id: number
  readiness_status: 'ready' | 'not_ready'
  blocking_gap_count: number
  blocking_gaps: BlockingGap[]
  p0_confirmed_count?: number
  p0_total?: number
  solution_readiness_status?: SolutionReadinessStatus
  capability_requirement_count?: number
  capability_supported?: number
  capability_partially_supported?: number
  capability_unverified?: number
  capability_gap?: number
}

export type NextAction = {
  customer_id: number
  readiness_status: 'ready' | 'not_ready'
  solution_readiness_status?: SolutionReadinessStatus | null
  recommended_action: string
  reason: string
  suggested_questions: string[]
}

export type ReconciliationType = 'new' | 'duplicate' | 'update' | 'resolve'

export type MatchedCurrentRequirement = {
  id: number
  category: string
  current_value: string | null
  status: string
  source_text: string | null
}

export type ExtractedRequirement = {
  category: string
  current_value: string
  status: string
  source_text: string
  reconciliation_type?: ReconciliationType
  matched_requirement_id?: number | null
  reconciliation_reason?: string | null
  matched_requirement?: MatchedCurrentRequirement | null
}

export type ExtractRequirementsResponse = {
  customer_id: number
  requirements: ExtractedRequirement[]
}

export type ReviewAction =
  | 'confirm'
  | 'keep_uncertain'
  | 'reject'
  | 'ignore'
  | 'update_existing'
  | 'update_and_confirm'
  | 'create_as_new'

export type RequirementReview = {
  action: ReviewAction
  category: string
  current_value: string
  status: string
  source_text: string
  matched_requirement_id?: number | null
}

export type ReviewRequirementsResponse = {
  customer_id: number
  saved_requirements: Requirement[]
  rejected_count: number
  created_count?: number
  updated_count?: number
  ignored_count?: number
}

export const P0_CATEGORIES = [
  'Business Problem',
  'Business Goal',
  'Current Environment',
  'Technical Requirement',
  'Deployment',
  'Data / Privacy',
] as const

export const CONTEXT_CATEGORIES = [
  'Business Problem',
  'Business Goal',
  'Current Environment',
] as const

export const CAPABILITY_VERIFIABLE_CATEGORIES = [
  'Technical Requirement',
  'Deployment',
  'Data / Privacy',
] as const

export type P0Category = (typeof P0_CATEGORIES)[number]

export const P0_CATEGORY_LABELS: Record<P0Category, string> = {
  'Business Problem': '业务问题',
  'Business Goal': '业务目标',
  'Current Environment': '当前环境',
  'Technical Requirement': '技术要求',
  Deployment: '部署',
  'Data / Privacy': '数据 / 隐私',
}

/** Domain identifiers. Display labels come from i18n `category.*`. */

export const REQUIREMENT_STATUSES: RequirementStatus[] = [
  'confirmed',
  'uncertain',
  'missing',
  'conflict',
]

export type RequirementUpdate = {
  current_value: string | null
  status: RequirementStatus
  source_text: string | null
}

export type RequirementHistoryItem = {
  version_number: number
  current_value: string | null
  status: RequirementStatus | string
  source_text: string | null
  created_at: string
}

export type RequirementHistoryResponse = {
  requirement_id: number
  history: RequirementHistoryItem[]
}

export type GroundingType =
  | 'grounded'
  | 'partially_grounded'
  | 'validation_required'
  | 'capability_gap'

export type CompanyEvidenceRef = {
  evidence_id?: number | null
  document_id: number
  document_filename: string
  page_number: number | null
  excerpt: string
}

export type SolutionComponentDraft = {
  name: string
  description: string
  why_recommended: string
  requirement_ids: number[]
  grounding_type: GroundingType
  unresolved_note: string | null
  evidence_ids: number[]
  company_evidence: CompanyEvidenceRef[]
}

export type RequirementTraceVia = 'objective' | 'component'

export type RequirementTrace = {
  requirement_id: number
  via: RequirementTraceVia
  component_index?: number | null
}

export type SolutionDraft = {
  customer_id: number
  solution_objective: string
  components: SolutionComponentDraft[]
  requirement_traces?: RequirementTrace[]
}

export type ComponentReviewStatus = 'pending' | 'accepted' | 'edited'

export type ReviewedSolutionComponent = SolutionComponentDraft & {
  localId: string
  reviewStatus: ComponentReviewStatus
}

export type ReviewedSolutionDraft = {
  customer_id: number
  solution_objective: string
  components: ReviewedSolutionComponent[]
  requirement_traces?: RequirementTrace[]
}

export type ApprovedSolutionStatus = 'approved' | 'needs_review'

export type ApprovedSolutionComponent = {
  id: number
  name: string
  description: string
  why_recommended: string
  review_state: string
  sort_order: number
  requirement_ids: number[]
  grounding_type?: GroundingType
  unresolved_note?: string | null
  company_evidence?: CompanyEvidenceRef[]
}

export type ApprovedRequirementSnapshot = {
  requirement_id: number
  category: string
  current_value: string | null
  status: string
  source_text: string | null
}

export type RequirementChange = {
  requirement_id: number | null
  category: string
  snapshot_category: string | null
  snapshot_current_value: string | null
  snapshot_status: string | null
  snapshot_source_text: string | null
  current_category: string | null
  current_value: string | null
  current_status: string | null
  current_source_text: string | null
}

export type ApprovedSolution = {
  id: number
  customer_id: number
  solution_objective: string
  status: ApprovedSolutionStatus
  is_current: boolean
  approved_at: string
  components: ApprovedSolutionComponent[]
  snapshots: ApprovedRequirementSnapshot[]
  changes: RequirementChange[]
  affected_components: { id: number; name: string }[]
  covered_requirements: number
  total_requirements: number
  covered_categories: number
  grounding_stale?: boolean
  unresolved_validation_count?: number
  capability_gap_count?: number
  requirement_traces?: RequirementTrace[]
  traces_recorded?: boolean
}

export type DocumentExtractionStatus = 'parsed' | 'failed'

export type CompanyDocument = {
  id: number
  original_filename: string
  file_size: number
  page_count: number | null
  extraction_status: DocumentExtractionStatus
  chunk_count: number
  created_at: string
}

export type DocumentChunk = {
  chunk_index: number
  page_number: number | null
  text: string
}

export type CompanyDocumentDetail = CompanyDocument & {
  chunks: DocumentChunk[]
}

export type CapabilityStatus =
  | 'supported'
  | 'partially_supported'
  | 'gap'
  | 'unverified'

export type CapabilityEvidence = {
  evidence_id?: number
  document_id: number
  document_filename: string
  page_number: number | null
  excerpt: string
}

export type CapabilityMatchItem = {
  requirement_id: number
  category: string
  current_value: string | null
  status: CapabilityStatus
  reason: string
  evidence: CapabilityEvidence[]
}

export type CapabilityMatchSummary = {
  confirmed_requirement_count: number
  supported: number
  partially_supported: number
  gap: number
  unverified: number
}

export type CapabilityMatchesResponse = {
  customer_id: number
  company_document_count: number
  rematch_needed: boolean
  summary: CapabilityMatchSummary
  matches: CapabilityMatchItem[]
}

export type AgentActionType =
  | 'requirements'
  | 'meeting_intelligence'
  | 'solution_readiness'
  | 'company_documents'

export type AgentReference = {
  kind: 'company' | 'customer' | string
  document_filename: string | null
  page_number: number | null
  excerpt: string
  label: string | null
}

export type AgentSuggestedAction = {
  type: AgentActionType | string
  label: string
}

export type AgentAskResponse = {
  answer: string
  suggested_actions: AgentSuggestedAction[]
  references: AgentReference[]
}

export type AgentChatTurn = {
  role: 'user' | 'assistant'
  content: string
  references?: AgentReference[]
  suggested_actions?: AgentSuggestedAction[]
}
