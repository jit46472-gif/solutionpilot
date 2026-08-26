import { ArrowRight } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  getApprovedSolution,
  getCustomer,
  getNextAction,
  getReadiness,
  getRequirements,
} from '../api/client'
import { NotFoundError } from '../api/errors'
import { useLocale } from '../i18n'
import type {
  ApprovedSolution,
  Customer,
  NextAction,
  Readiness,
  Requirement,
  ReviewedSolutionDraft,
} from '../types'
import { CustomerAgent, agentActionToTab } from './CustomerAgent'
import { CustomerHeader } from './CustomerHeader'
import { DiscoveryOverview } from './DiscoveryOverview'
import { MeetingIntelligence } from './MeetingIntelligence'
import { NextActionPanel } from './NextActionPanel'
import { ReadinessPanel } from './ReadinessPanel'
import { RequirementsWorkspace } from './RequirementsWorkspace'
import { SolutionReadinessWorkspace } from './SolutionReadinessWorkspace'
import { WorkspaceTabs, type WorkspaceTab } from './WorkspaceTabs'

export function CustomerWorkspace() {
  const { customerId } = useParams()
  const navigate = useNavigate()
  const { t } = useLocale()
  const id = Number(customerId)

  const [loading, setLoading] = useState(true)
  const [notFound, setNotFound] = useState(false)
  const [customerError, setCustomerError] = useState<string | null>(null)
  const [customer, setCustomer] = useState<Customer | null>(null)
  const [requirements, setRequirements] = useState<Requirement[]>([])
  const [requirementsError, setRequirementsError] = useState<string | null>(null)
  const [readiness, setReadiness] = useState<Readiness | null>(null)
  const [readinessError, setReadinessError] = useState<string | null>(null)
  const [nextAction, setNextAction] = useState<NextAction | null>(null)
  const [nextActionError, setNextActionError] = useState<string | null>(null)
  const [tab, setTab] = useState<WorkspaceTab>('overview')
  const [solutionDraft, setSolutionDraft] = useState<ReviewedSolutionDraft | null>(null)
  const [approvedSolution, setApprovedSolution] =
    useState<ApprovedSolution | null>(null)

  const loadWorkspace = useCallback(async () => {
    if (!Number.isInteger(id) || id <= 0) {
      setNotFound(true)
      setLoading(false)
      return
    }

    setLoading(true)
    setNotFound(false)
    setCustomerError(null)
    setRequirementsError(null)
    setReadinessError(null)
    setNextActionError(null)

    try {
      const customerData = await getCustomer(id)
      setCustomer(customerData)
    } catch (error) {
      setCustomer(null)
      setLoading(false)
      if (error instanceof NotFoundError) {
        setNotFound(true)
        return
      }
      setCustomerError(t('workspace.loadErrorTitle'))
      return
    }

    const [requirementsResult, readinessResult, nextActionResult, solutionResult] =
      await Promise.allSettled([
        getRequirements(id),
        getReadiness(id),
        getNextAction(id),
        getApprovedSolution(id),
      ])

    if (requirementsResult.status === 'fulfilled') {
      setRequirements(requirementsResult.value)
    } else {
      setRequirements([])
      setRequirementsError(t('errors.loadRequirements'))
    }

    if (readinessResult.status === 'fulfilled') {
      setReadiness(readinessResult.value)
    } else {
      setReadiness(null)
      setReadinessError(t('errors.loadReadiness'))
    }

    if (nextActionResult.status === 'fulfilled') {
      setNextAction(nextActionResult.value)
    } else {
      setNextAction(null)
      setNextActionError(t('errors.loadNextAction'))
    }

    if (solutionResult.status === 'fulfilled') {
      setApprovedSolution(solutionResult.value)
    } else {
      setApprovedSolution(null)
    }

    setLoading(false)
  }, [id])

  const refreshDerivedData = useCallback(async () => {
    if (!Number.isInteger(id) || id <= 0) {
      return
    }

    const [requirementsResult, readinessResult, nextActionResult, solutionResult] =
      await Promise.allSettled([
        getRequirements(id),
        getReadiness(id),
        getNextAction(id),
        getApprovedSolution(id),
      ])

    if (requirementsResult.status === 'fulfilled') {
      setRequirements(requirementsResult.value)
      setRequirementsError(null)
    } else {
      setRequirementsError(t('errors.loadRequirements'))
    }

    if (readinessResult.status === 'fulfilled') {
      setReadiness(readinessResult.value)
      setReadinessError(null)
    } else {
      setReadinessError(t('errors.loadReadiness'))
    }

    if (nextActionResult.status === 'fulfilled') {
      setNextAction(nextActionResult.value)
      setNextActionError(null)
    } else {
      setNextActionError(t('errors.loadNextAction'))
    }

    if (solutionResult.status === 'fulfilled') {
      setApprovedSolution(solutionResult.value)
    }
  }, [id])

  useEffect(() => {
    void loadWorkspace()
    setSolutionDraft(null)
    setApprovedSolution(null)
  }, [loadWorkspace])

  if (notFound) {
    return (
      <div className="page">
        <div className="empty-state workspace-empty">
          <div className="empty-title">{t('workspace.notFoundTitle')}</div>
          <p className="empty-copy">{t('workspace.notFoundCopy')}</p>
          <Link to="/" className="btn btn-secondary">
            {t('workspace.backDashboard')}
          </Link>
        </div>
      </div>
    )
  }

  if (customerError) {
    return (
      <div className="page">
        <div className="empty-state workspace-empty">
          <div className="empty-title">{t('workspace.loadErrorTitle')}</div>
          <p className="empty-copy">{t('workspace.loadErrorCopy')}</p>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              void loadWorkspace()
            }}
          >
            {t('common.retry')}
          </button>
        </div>
      </div>
    )
  }

  if (loading || !customer) {
    return (
      <div className="page workspace">
        <WorkspaceSkeleton />
      </div>
    )
  }

  return (
    <div className="page workspace">
      <CustomerHeader
        customer={customer}
        readinessStatus={readiness?.readiness_status ?? null}
      />
      <WorkspaceTabs active={tab} onChange={setTab} />

      {tab === 'overview' ? (
      <div className="workspace-layout">
        <div>
          <DiscoveryOverview
            requirements={requirements}
            error={requirementsError}
            onRetry={() => {
              void loadWorkspace()
            }}
          />
          <div className="intel-cta">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setTab('intelligence')}
            >
              {t('workspace.startIntel')}
              <ArrowRight size={14} />
            </button>
          </div>
        </div>

        <aside className="workspace-aside">
          <ReadinessPanel
            readiness={readiness}
            error={readinessError}
            onRetry={() => {
              void loadWorkspace()
            }}
          />
          <NextActionPanel
            nextAction={nextAction}
            error={nextActionError}
            onRetry={() => {
              void loadWorkspace()
            }}
          />
        </aside>
      </div>
      ) : null}
      <div hidden={tab !== 'intelligence'}>
        <MeetingIntelligence
          customerId={customer.id}
          onReviewSaved={() => {
            void refreshDerivedData()
          }}
        />
      </div>
      {tab === 'requirements' ? (
        <RequirementsWorkspace
          requirements={requirements}
          error={requirementsError}
          onRetry={() => {
            void loadWorkspace()
          }}
          onSaved={() => {
            void refreshDerivedData()
          }}
        />
      ) : null}
      {tab === 'readiness' ? (
        <SolutionReadinessWorkspace
          customerId={customer.id}
          requirements={requirements}
          readiness={readiness}
          readinessError={readinessError}
          nextAction={nextAction}
          nextActionError={nextActionError}
          draft={solutionDraft}
          approvedSolution={approvedSolution}
          onDraftChange={setSolutionDraft}
          onApprovedChange={setApprovedSolution}
          onRetryDerived={() => {
            void loadWorkspace()
          }}
        />
      ) : null}
      {tab === 'agent' ? (
        <CustomerAgent
          customer={customer}
          requirements={requirements}
          readiness={readiness}
          nextAction={nextAction}
          approvedSolution={approvedSolution}
          onNavigate={(target) => {
            const mapped = agentActionToTab(target)
            if (mapped === 'documents') {
              navigate('/documents')
              return
            }
            setTab(mapped)
          }}
        />
      ) : null}
    </div>
  )
}

function WorkspaceSkeleton() {
  return (
    <>
      <div className="skel skel-short" style={{ width: 160, marginBottom: 16 }} />
      <div className="skel skel-wide" style={{ width: 240, height: 22, marginBottom: 10 }} />
      <div className="skel skel-mid" style={{ width: '70%', marginBottom: 24 }} />
      <div className="workspace-tabs">
        <span className="skel" style={{ width: 72, height: 12 }} />
        <span className="skel" style={{ width: 140, height: 12 }} />
        <span className="skel" style={{ width: 110, height: 12 }} />
      </div>
      <div className="workspace-layout">
        <div className="req-grid">
          {Array.from({ length: 6 }).map((_, index) => (
            <div className="req-item" key={index}>
              <span className="skel skel-mid" />
              <span className="skel skel-wide" style={{ marginTop: 12 }} />
            </div>
          ))}
        </div>
        <div className="workspace-aside">
          <div className="side-panel">
            <span className="skel skel-mid" />
            <span className="skel skel-short" style={{ marginTop: 16 }} />
            <span className="skel skel-wide" style={{ marginTop: 12 }} />
          </div>
          <div className="side-panel">
            <span className="skel skel-mid" />
            <span className="skel skel-wide" style={{ marginTop: 16 }} />
            <span className="skel skel-wide" style={{ marginTop: 12 }} />
          </div>
        </div>
      </div>
    </>
  )
}
