import type {
  AgentAskResponse,
  ApprovedSolution,
  CompanyDocument,
  CompanyDocumentDetail,
  CapabilityMatchesResponse,
  DashboardMetrics,
  Customer,
  CustomerCreate,
  ExtractedRequirement,
  ExtractRequirementsResponse,
  NextAction,
  Readiness,
  Requirement,
  RequirementHistoryResponse,
  RequirementReview,
  RequirementUpdate,
  ReviewedSolutionDraft,
  ReviewRequirementsResponse,
  SolutionDraft,
} from '../types'
import { getStoredLocale } from '../i18n'
import { NotFoundError } from './errors'

async function request<T>(path: string, fallbackMessage: string): Promise<T> {
  const response = await fetch(path)

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (!response.ok) {
    throw new Error(fallbackMessage)
  }

  return response.json() as Promise<T>
}

export async function getCustomers(): Promise<Customer[]> {
  return request<Customer[]>('/customers', 'Unable to load customers')
}

export async function getDashboardMetrics(): Promise<DashboardMetrics> {
  return request<DashboardMetrics>(
    '/dashboard/metrics',
    'Unable to load dashboard metrics',
  )
}

export async function createCustomer(payload: CustomerCreate): Promise<Customer> {
  const response = await fetch('/customers', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

  if (!response.ok) {
    console.error('create customer failed', response.status)
    throw new Error('Unable to create customer')
  }

  return response.json() as Promise<Customer>
}

export async function deleteCustomer(
  customerId: number,
): Promise<{ customer_id: number; deleted: boolean }> {
  const response = await fetch(`/customers/${customerId}`, {
    method: 'DELETE',
  })

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (!response.ok) {
    console.error('delete customer failed', response.status)
    throw new Error('Unable to delete customer')
  }

  return response.json() as Promise<{ customer_id: number; deleted: boolean }>
}

export async function getCustomer(customerId: number): Promise<Customer> {
  return request<Customer>(
    `/customers/${customerId}`,
    'Unable to load customer',
  )
}

export async function getRequirements(
  customerId: number,
): Promise<Requirement[]> {
  return request<Requirement[]>(
    `/customers/${customerId}/requirements`,
    'Unable to load requirements',
  )
}

export async function updateRequirement(
  requirementId: number,
  payload: RequirementUpdate,
): Promise<Requirement> {
  const response = await fetch(`/requirements/${requirementId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (!response.ok) {
    console.error('update requirement failed', response.status)
    throw new Error('Unable to update requirement')
  }

  return response.json() as Promise<Requirement>
}

export async function getRequirementHistory(
  requirementId: number,
): Promise<RequirementHistoryResponse> {
  return request<RequirementHistoryResponse>(
    `/requirements/${requirementId}/history`,
    'Unable to load requirement history',
  )
}

export async function getReadiness(customerId: number): Promise<Readiness> {
  return request<Readiness>(
    `/customers/${customerId}/readiness`,
    'Unable to load readiness',
  )
}

export async function getNextAction(customerId: number): Promise<NextAction> {
  return request<NextAction>(
    `/customers/${customerId}/next-action?language=${getStoredLocale()}`,
    'Unable to load next action',
  )
}

export async function extractRequirements(
  customerId: number,
  transcript: string,
): Promise<ExtractedRequirement[]> {
  const response = await fetch(
    `/customers/${customerId}/extract-requirements`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ transcript, language: getStoredLocale() }),
    },
  )

  if (!response.ok) {
    console.error('extract-requirements failed', response.status)
    throw new Error('Unable to extract requirements')
  }

  const data = (await response.json()) as ExtractRequirementsResponse
  return data.requirements
}

export async function reviewRequirements(
  customerId: number,
  reviews: RequirementReview[],
): Promise<ReviewRequirementsResponse> {
  const response = await fetch(
    `/customers/${customerId}/review-requirements`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reviews }),
    },
  )

  if (!response.ok) {
    console.error('review-requirements failed', response.status)
    throw new Error('Unable to save review')
  }

  return response.json() as Promise<ReviewRequirementsResponse>
}

export async function generateSolutionDraft(
  customerId: number,
): Promise<SolutionDraft> {
  const response = await fetch(
    `/customers/${customerId}/solution-draft?language=${getStoredLocale()}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    },
  )

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (!response.ok) {
    if (response.status === 409) {
      let detail = ''
      try {
        const data = (await response.json()) as { detail?: unknown }
        if (typeof data.detail === 'string') {
          detail = data.detail
        }
      } catch {
        // keep default
      }
      if (detail.includes('Capability matching')) {
        throw new Error('CAPABILITY_MATCH_REQUIRED')
      }
      if (detail.includes('not ready')) {
        throw new Error('CUSTOMER_NOT_READY')
      }
    }
    console.error('solution-draft failed', response.status)
    throw new Error('Unable to generate solution draft')
  }

  return response.json() as Promise<SolutionDraft>
}

export async function getApprovedSolution(
  customerId: number,
): Promise<ApprovedSolution | null> {
  const response = await fetch(`/customers/${customerId}/solution`)

  if (response.status === 404) {
    return null
  }

  if (!response.ok) {
    throw new Error('Unable to load approved solution')
  }

  return response.json() as Promise<ApprovedSolution>
}

export async function approveSolution(
  customerId: number,
  draft: ReviewedSolutionDraft,
): Promise<ApprovedSolution> {
  const response = await fetch(`/customers/${customerId}/solutions/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      solution_objective: draft.solution_objective,
      components: draft.components.map((component) => ({
        name: component.name,
        description: component.description,
        why_recommended: component.why_recommended,
        review_state: component.reviewStatus,
        requirement_ids: component.requirement_ids,
        grounding_type: component.grounding_type,
        unresolved_note: component.unresolved_note,
        evidence_ids: component.evidence_ids,
      })),
      requirement_traces: draft.requirement_traces ?? [],
    }),
  })

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (!response.ok) {
    console.error('approve solution failed', response.status)
    throw new Error('Unable to approve solution')
  }

  return response.json() as Promise<ApprovedSolution>
}

export async function getCompanyDocuments(): Promise<CompanyDocument[]> {
  return request<CompanyDocument[]>(
    '/documents',
    'Unable to load company documents',
  )
}

export async function getCompanyDocument(
  documentId: number,
): Promise<CompanyDocumentDetail> {
  return request<CompanyDocumentDetail>(
    `/documents/${documentId}`,
    'Unable to load document',
  )
}

export async function uploadCompanyDocument(
  file: File,
): Promise<CompanyDocument> {
  const body = new FormData()
  body.append('file', file)
  const response = await fetch('/documents', {
    method: 'POST',
    body,
  })

  if (!response.ok) {
    let message = '文档解析失败，请确认 PDF 包含可提取文本后重试。'
    try {
      const data = (await response.json()) as { detail?: unknown }
      if (typeof data.detail === 'string' && data.detail.trim()) {
        message = data.detail
      }
    } catch {
      // keep default message
    }
    throw new Error(message)
  }

  return response.json() as Promise<CompanyDocument>
}

export async function deleteCompanyDocument(
  documentId: number,
): Promise<{ document_id: number; deleted: boolean }> {
  const response = await fetch(`/documents/${documentId}`, {
    method: 'DELETE',
  })

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (!response.ok) {
    throw new Error('Unable to delete document')
  }

  return response.json() as Promise<{ document_id: number; deleted: boolean }>
}

export async function getCapabilityMatches(
  customerId: number,
): Promise<CapabilityMatchesResponse> {
  return request<CapabilityMatchesResponse>(
    `/customers/${customerId}/capability-matches`,
    'Unable to load capability matches',
  )
}

export async function runCapabilityMatching(
  customerId: number,
): Promise<CapabilityMatchesResponse> {
  const response = await fetch(
    `/customers/${customerId}/capability-matches?language=${getStoredLocale()}`,
    {
      method: 'POST',
    },
  )

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (!response.ok) {
    throw new Error('Unable to run capability matching')
  }

  return response.json() as Promise<CapabilityMatchesResponse>
}

export async function exportSolutionBrief(
  customerId: number,
): Promise<{ blob: Blob; filename: string }> {
  const response = await fetch(
    `/customers/${customerId}/solution/export?language=${getStoredLocale()}`,
  )

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (response.status === 409) {
    let detail = '请先生成并批准解决方案，再导出方案文档。'
    try {
      const data = (await response.json()) as { detail?: unknown }
      if (typeof data.detail === 'string' && data.detail.trim()) {
        detail = data.detail
      }
    } catch {
      // keep default
    }
    throw new Error(detail)
  }

  if (!response.ok) {
    throw new Error('无法导出方案 PDF')
  }

  const blob = await response.blob()
  const disposition = response.headers.get('Content-Disposition') || ''
  const utfMatch = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  const asciiMatch = disposition.match(/filename="([^"]+)"/i)
  let filename = 'SolutionPilot_Solution_Brief.pdf'
  if (utfMatch?.[1]) {
    filename = decodeURIComponent(utfMatch[1])
  } else if (asciiMatch?.[1]) {
    filename = asciiMatch[1]
  }
  return { blob, filename }
}

export async function askCustomerAgent(
  customerId: number,
  message: string,
  recentMessages: { role: 'user' | 'assistant'; content: string }[],
): Promise<AgentAskResponse> {
  const response = await fetch(`/customers/${customerId}/agent`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      message,
      recent_messages: recentMessages.slice(-6),
      language: getStoredLocale(),
    }),
  })

  if (response.status === 404) {
    throw new NotFoundError()
  }

  if (!response.ok) {
    throw new Error('Unable to ask agent')
  }

  return response.json() as Promise<AgentAskResponse>
}
