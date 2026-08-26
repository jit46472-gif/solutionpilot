import { useMemo, useState } from 'react'
import { translateOrSelf, useLocale } from '../i18n'
import { formatUpdatedAt } from '../lib/format'
import {
  P0_CATEGORIES,
  type P0Category,
  type Requirement,
} from '../types'
import { EditRequirementModal } from './EditRequirementModal'
import { RequirementHistoryModal } from './RequirementHistoryModal'

type RequirementsWorkspaceProps = {
  requirements: Requirement[]
  error: string | null
  onRetry: () => void
  onSaved: () => void
}

function requirementsForCategory(
  requirements: Requirement[],
  category: P0Category,
): Requirement[] {
  return requirements.filter((item) => item.category === category)
}

export function RequirementsWorkspace({
  requirements,
  error,
  onRetry,
  onSaved,
}: RequirementsWorkspaceProps) {
  const { t } = useLocale()
  const [editing, setEditing] = useState<Requirement | null>(null)
  const [historyFor, setHistoryFor] = useState<Requirement | null>(null)

  const summary = useMemo(() => {
    const total = requirements.length
    const confirmed = requirements.filter((item) => item.status === 'confirmed').length
    const uncertain = requirements.filter((item) => item.status === 'uncertain').length
    const missing = requirements.filter((item) => item.status === 'missing').length
    const conflict = requirements.filter((item) => item.status === 'conflict').length
    const parts = [
      confirmed ? t('requirements.countConfirmed', { n: confirmed }) : null,
      uncertain ? t('requirements.countUncertain', { n: uncertain }) : null,
      missing ? t('requirements.countMissing', { n: missing }) : null,
      conflict ? t('requirements.countConflict', { n: conflict }) : null,
    ].filter((part): part is string => part !== null)

    return {
      total,
      parts: parts.length > 0 ? parts.join(' · ') : t('requirements.noneCaptured'),
    }
  }, [requirements, t])

  if (error) {
    return (
      <div className="req-workspace">
        <RequirementsHeader total={0} parts={t('requirements.loadParts')} />
        <div className="intel-error">
          <p className="empty-title">{t('requirements.loadError')}</p>
          <p className="empty-copy">{error}</p>
          <button type="button" className="btn btn-secondary" onClick={onRetry}>
            {t('common.retry')}
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="req-workspace">
      <RequirementsHeader total={summary.total} parts={summary.parts} />

      <div className="req-category-list">
        {P0_CATEGORIES.map((category) => {
          const items = requirementsForCategory(requirements, category)
          return (
            <section key={category} className="req-category-block">
              <h3 className="req-category-heading">
                {translateOrSelf(t, 'category', category)}
              </h3>
              {items.length === 0 ? (
                <p className="req-empty-capture">{t('requirements.notCaptured')}</p>
              ) : (
                <div className="req-current-list">
                  {items.map((requirement) => (
                    <CurrentRequirementCard
                      key={requirement.id}
                      requirement={requirement}
                      onEdit={() => setEditing(requirement)}
                      onViewHistory={() => setHistoryFor(requirement)}
                    />
                  ))}
                </div>
              )}
            </section>
          )
        })}
      </div>

      {editing ? (
        <EditRequirementModal
          requirement={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            setHistoryFor(null)
            onSaved()
          }}
        />
      ) : null}
      {historyFor ? (
        <RequirementHistoryModal
          requirement={historyFor}
          onClose={() => setHistoryFor(null)}
        />
      ) : null}
    </div>
  )
}

function RequirementsHeader({
  total,
  parts,
}: {
  total: number
  parts: string
}) {
  const { t } = useLocale()

  return (
    <header className="req-workspace-header">
      <h2 className="req-workspace-title">{t('requirements.title')}</h2>
      <p className="req-workspace-subtitle">{t('requirements.subtitle')}</p>
      <p className="req-workspace-summary">
        {t('requirements.summary', { total })}
        <span>{parts}</span>
      </p>
    </header>
  )
}

function CurrentRequirementCard({
  requirement,
  onEdit,
  onViewHistory,
}: {
  requirement: Requirement
  onEdit: () => void
  onViewHistory: () => void
}) {
  const { t, locale } = useLocale()
  const tone = ['confirmed', 'uncertain', 'missing', 'conflict'].includes(
    requirement.status,
  )
    ? requirement.status
    : 'missing'

  return (
    <article className="req-current-card">
      <div className="req-item-top">
        <h4 className="req-category">
          {translateOrSelf(t, 'category', requirement.category)}
        </h4>
        <span className={`status-dot-label status-${tone}`}>
          <span className="status-dot" aria-hidden="true" />
          {translateOrSelf(t, 'status', requirement.status)}
        </span>
      </div>
      <p className="req-value">
        {requirement.current_value?.trim() || t('common.dash')}
      </p>
      <div className="source-block">
        <p className="field-label">{t('requirements.sourceEvidence')}</p>
        {requirement.source_text?.trim() ? (
          <blockquote>{requirement.source_text}</blockquote>
        ) : (
          <p className="req-value is-empty">{t('requirements.noSource')}</p>
        )}
      </div>
      <p className="req-updated">
        {t('requirements.lastUpdated', {
          date: formatUpdatedAt(requirement.updated_at, locale),
        })}
      </p>
      <div className="req-card-actions">
        <button type="button" className="text-action" onClick={onEdit}>
          {t('common.edit')}
        </button>
        <button type="button" className="text-action is-subtle" onClick={onViewHistory}>
          {t('requirements.viewHistory')}
        </button>
      </div>
    </article>
  )
}
