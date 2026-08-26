import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { askCustomerAgent, getCapabilityMatches } from '../api/client'
import { translateOrSelf, useLocale } from '../i18n'
import type { Vars } from '../i18n/types'
import type { WorkspaceTab } from './WorkspaceTabs'
import {
  P0_CATEGORIES,
  type AgentActionType,
  type AgentChatTurn,
  type AgentReference,
  type ApprovedSolution,
  type CapabilityMatchesResponse,
  type Customer,
  type NextAction,
  type Readiness,
  type Requirement,
} from '../types'

type Translate = (key: string, vars?: Vars) => string

type CustomerAgentProps = {
  customer: Customer
  requirements: Requirement[]
  readiness: Readiness | null
  nextAction: NextAction | null
  approvedSolution: ApprovedSolution | null
  onNavigate: (target: AgentActionType) => void
}

export function CustomerAgent({
  customer,
  requirements,
  readiness,
  nextAction,
  approvedSolution,
  onNavigate,
}: CustomerAgentProps) {
  const { t, locale } = useLocale()
  const [capability, setCapability] = useState<CapabilityMatchesResponse | null>(
    null,
  )
  const [turns, setTurns] = useState<AgentChatTurn[]>([])
  const [draft, setDraft] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    void getCapabilityMatches(customer.id)
      .then((result) => {
        if (!cancelled) {
          setCapability(result)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setCapability(null)
        }
      })
    return () => {
      cancelled = true
    }
  }, [customer.id])

  const prompts = useMemo(
    () =>
      suggestedPrompts({
        requirements,
        readiness,
        capability,
        approvedSolution,
        t,
      }),
    [requirements, readiness, capability, approvedSolution, locale, t],
  )

  async function sendMessage(text: string) {
    const message = text.trim()
    if (!message || sending) {
      return
    }
    setSending(true)
    setError(null)
    setTurns((current) => [...current, { role: 'user', content: message }])
    setDraft('')
    const recent = turns
      .filter((turn) => turn.role === 'user' || turn.role === 'assistant')
      .map((turn) => ({ role: turn.role, content: turn.content }))
    try {
      const result = await askCustomerAgent(customer.id, message, recent)
      setTurns((current) => [
        ...current,
        {
          role: 'assistant',
          content: result.answer,
          references: result.references,
          suggested_actions: result.suggested_actions,
        },
      ])
    } catch {
      setError(t('agent.error'))
    } finally {
      setSending(false)
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    void sendMessage(draft)
  }

  return (
    <section className="agent-workspace">
      <header className="req-workspace-header">
        <h2 className="req-workspace-title">{t('agent.title')}</h2>
        <p className="req-workspace-subtitle">{t('agent.subtitle')}</p>
        <p className="agent-context">
          {t('agent.currentCustomer', { name: customer.name })}
        </p>
      </header>

      <CustomerStateCard
        requirements={requirements}
        readiness={readiness}
        capability={capability}
        approvedSolution={approvedSolution}
        nextAction={nextAction}
      />

      <section className="agent-prompts">
        <p className="field-label">{t('agent.suggested')}</p>
        <div className="agent-prompt-list">
          {prompts.map((prompt) => (
            <button
              key={prompt}
              type="button"
              className="agent-prompt"
              disabled={sending}
              onClick={() => {
                void sendMessage(prompt)
              }}
            >
              {prompt}
            </button>
          ))}
        </div>
      </section>

      <div className="agent-thread">
        {turns.length === 0 ? (
          <p className="capability-muted">{t('agent.empty')}</p>
        ) : (
          turns.map((turn, index) => (
            <article
              key={`${turn.role}-${index}`}
              className={`agent-bubble is-${turn.role}`}
            >
              <p className="agent-bubble-label">
                {turn.role === 'user' ? t('agent.you') : t('agent.assistant')}
              </p>
              <p className="agent-bubble-text">{turn.content}</p>
              {turn.suggested_actions && turn.suggested_actions.length > 0 ? (
                <div className="agent-actions">
                  {turn.suggested_actions.map((action) => (
                    <button
                      key={action.type}
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => onNavigate(action.type as AgentActionType)}
                    >
                      {agentActionLabel(action.type, t)}
                    </button>
                  ))}
                </div>
              ) : null}
              {turn.references && turn.references.length > 0 ? (
                <AgentReferenceBlocks references={turn.references} />
              ) : null}
            </article>
          ))
        )}
        {sending ? (
          <p className="capability-muted">{t('agent.thinking')}</p>
        ) : null}
        {error ? <p className="modal-error">{error}</p> : null}
      </div>

      <form className="agent-composer" onSubmit={handleSubmit}>
        <input
          type="text"
          value={draft}
          placeholder={t('agent.placeholder')}
          disabled={sending}
          onChange={(event) => setDraft(event.target.value)}
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={sending || !draft.trim()}
        >
          {t('agent.send')}
        </button>
      </form>
    </section>
  )
}

function agentActionLabel(type: string, t: Translate): string {
  if (type === 'requirements') {
    return t('agent.actionRequirements')
  }
  if (type === 'meeting_intelligence') {
    return t('agent.actionMeeting')
  }
  if (type === 'solution_readiness') {
    return t('agent.actionReadiness')
  }
  if (type === 'company_documents') {
    return t('agent.actionDocuments')
  }
  return type
}

function uniqueReferences(references: AgentReference[]): AgentReference[] {
  const seen = new Set<string>()
  const unique: AgentReference[] = []
  for (const reference of references) {
    const key = [
      reference.kind,
      reference.document_filename ?? '',
      String(reference.page_number ?? ''),
      reference.excerpt,
    ].join('\u0001')
    if (seen.has(key)) {
      continue
    }
    seen.add(key)
    unique.push(reference)
  }
  return unique
}

function referenceCaption(reference: AgentReference, t: Translate): string {
  if (reference.kind === 'company') {
    const page =
      reference.page_number != null
        ? ` · ${t('common.pageN', { n: reference.page_number })}`
        : ''
    return `${reference.document_filename || t('agent.companyDoc')}${page}`
  }
  return t('agent.meetingSource')
}

function AgentReferenceGroup({
  title,
  references,
}: {
  title: string
  references: AgentReference[]
}) {
  const { t } = useLocale()
  const [expanded, setExpanded] = useState(false)
  if (references.length === 0) {
    return null
  }
  return (
    <div className="agent-ref-group">
      <p className="field-label">
        {title} · {t('agent.count', { n: references.length })}
      </p>
      <ul className="agent-ref-index">
        {references.map((reference, index) => (
          <li key={`${reference.kind}-${index}`}>
            {expanded ? '▼ ' : ''}
            {referenceCaption(reference, t)}
            {expanded ? <blockquote>“{reference.excerpt}”</blockquote> : null}
          </li>
        ))}
      </ul>
      <button
        type="button"
        className="capability-more"
        onClick={() => setExpanded((value) => !value)}
      >
        {expanded ? t('agent.hideEvidence') : t('agent.showEvidence')}
      </button>
    </div>
  )
}

function AgentReferenceBlocks({
  references,
}: {
  references: AgentReference[]
}) {
  const { t } = useLocale()
  const unique = uniqueReferences(references)
  const company = unique.filter((item) => item.kind === 'company')
  const customer = unique.filter((item) => item.kind === 'customer')
  const other = unique.filter(
    (item) => item.kind !== 'company' && item.kind !== 'customer',
  )
  return (
    <div className="agent-refs">
      <AgentReferenceGroup title={t('agent.companyEvidence')} references={company} />
      <AgentReferenceGroup title={t('agent.customerEvidence')} references={customer} />
      <AgentReferenceGroup title={t('agent.evidence')} references={other} />
    </div>
  )
}

function CustomerStateCard({
  requirements,
  readiness,
  capability,
  approvedSolution,
  nextAction,
}: {
  requirements: Requirement[]
  readiness: Readiness | null
  capability: CapabilityMatchesResponse | null
  approvedSolution: ApprovedSolution | null
  nextAction: NextAction | null
}) {
  const { t } = useLocale()
  const ready = readiness?.readiness_status === 'ready'
  const blockingCategories = new Set(
    (readiness?.blocking_gaps ?? []).map((gap) => gap.category),
  )
  const p0Confirmed = ready
    ? P0_CATEGORIES.length
    : P0_CATEGORIES.length - blockingCategories.size
  const summary = capability?.summary
  const rematchNeeded = capability?.rematch_needed ?? true
  const solutionLabel = !approvedSolution
    ? t('agent.noSolution')
    : approvedSolution.grounding_stale
      ? t('agent.staleSolution')
      : approvedSolution.status === 'needs_review'
        ? translateOrSelf(t, 'status', 'needs_review')
        : translateOrSelf(t, 'status', 'approved')

  return (
    <section className="agent-summary">
      <p className="field-label">{t('agent.state')}</p>
      <ul className="agent-summary-list">
        <li>
          <span>{t('agent.reqReadiness')}</span>
          <strong>
            {ready ? t('agent.readyLabel') : t('agent.notReadyLabel')} ·{' '}
            {t('agent.p0Progress', {
              ready: p0Confirmed,
              total: P0_CATEGORIES.length,
            })}
          </strong>
        </li>
        <li>
          <span>{t('agent.companyCap')}</span>
          <strong>
            {!capability || capability.company_document_count === 0
              ? t('agent.noDocs')
              : rematchNeeded
                ? t('agent.needMatch')
                : t('agent.capSummary', {
                    supported: summary?.supported ?? 0,
                    partial: summary?.partially_supported ?? 0,
                    gap: summary?.gap ?? 0,
                    unverified: summary?.unverified ?? 0,
                  })}
          </strong>
        </li>
        <li>
          <span>{t('agent.solutionState')}</span>
          <strong>{solutionLabel}</strong>
        </li>
      </ul>
      <div className="agent-next">
        <p className="field-label">{t('agent.next')}</p>
        <p className="req-value">
          {nextStepCopy({
            requirements,
            readiness,
            capability,
            approvedSolution,
            nextAction,
            t,
          })}
        </p>
      </div>
    </section>
  )
}

function nextStepCopy({
  requirements,
  readiness,
  capability,
  approvedSolution,
  nextAction,
  t,
}: {
  requirements: Requirement[]
  readiness: Readiness | null
  capability: CapabilityMatchesResponse | null
  approvedSolution: ApprovedSolution | null
  nextAction: NextAction | null
  t: Translate
}): string {
  if (requirements.length === 0) {
    return t('agent.stepNoReqs')
  }
  if (readiness?.readiness_status !== 'ready') {
    return nextAction?.recommended_action || t('agent.stepNotReady')
  }
  if ((capability?.company_document_count ?? 0) === 0) {
    return t('agent.stepNoDocs')
  }
  if (capability?.rematch_needed) {
    return t('agent.stepRematch')
  }
  if (approvedSolution?.grounding_stale) {
    return t('agent.stepStale')
  }
  if (approvedSolution?.status === 'needs_review') {
    return t('agent.stepReview')
  }
  if (
    (capability?.summary.unverified ?? 0) > 0 ||
    (capability?.summary.gap ?? 0) > 0 ||
    (capability?.summary.partially_supported ?? 0) > 0
  ) {
    return t('agent.stepUnverified')
  }
  return nextAction?.recommended_action || t('agent.stepReady')
}

function suggestedPrompts({
  requirements,
  readiness,
  capability,
  approvedSolution,
  t,
}: {
  requirements: Requirement[]
  readiness: Readiness | null
  capability: CapabilityMatchesResponse | null
  approvedSolution: ApprovedSolution | null
  t: Translate
}): string[] {
  if (requirements.length === 0) {
    return [
      t('agent.promptOverview'),
      t('agent.promptMissing'),
      t('agent.promptNextMeeting'),
      t('agent.promptWhyNotReady'),
    ]
  }
  if (readiness?.readiness_status !== 'ready') {
    return [
      t('agent.promptMissing'),
      t('agent.promptNextMeeting'),
      t('agent.promptWhyNotReady'),
      t('agent.promptUncertain'),
    ]
  }
  if (
    approvedSolution?.status === 'needs_review' ||
    approvedSolution?.grounding_stale
  ) {
    return [
      t('agent.promptWhyReview'),
      t('agent.promptAffected'),
      t('agent.promptWhatChanged'),
      t('agent.promptHowNext'),
    ]
  }
  if (
    (capability?.summary.unverified ?? 0) > 0 ||
    (capability?.summary.partially_supported ?? 0) > 0
  ) {
    return [
      t('agent.promptCanWe'),
      t('agent.promptUnverifiedWhich'),
      t('agent.promptCustomerMeeting'),
      t('agent.promptOverview'),
    ]
  }
  return [
    t('agent.promptOverview'),
    t('agent.promptCanWe'),
    t('agent.promptWhyRecommend'),
    t('agent.promptWhichDocs'),
    t('agent.promptCustomerMeeting'),
  ]
}

export function agentActionToTab(type: AgentActionType): WorkspaceTab | 'documents' {
  if (type === 'requirements') {
    return 'requirements'
  }
  if (type === 'meeting_intelligence') {
    return 'intelligence'
  }
  if (type === 'solution_readiness') {
    return 'readiness'
  }
  return 'documents'
}
