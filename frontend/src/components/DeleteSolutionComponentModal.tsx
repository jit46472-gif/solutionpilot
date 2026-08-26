import { useEffect, useId } from 'react'
import { translateOrSelf, useLocale } from '../i18n'
import { P0_CATEGORIES } from '../types'
import type { DeleteImpact } from '../lib/solutionCoverage'
import type { ReviewedSolutionComponent } from '../types'

type DeleteSolutionComponentModalProps = {
  component: ReviewedSolutionComponent
  impact: DeleteImpact
  onClose: () => void
  onConfirm: () => void
}

export function DeleteSolutionComponentModal({
  component,
  impact,
  onClose,
  onConfirm,
}: DeleteSolutionComponentModalProps) {
  const { t } = useLocale()
  const titleId = useId()
  const warning = impact.losesRequirementCoverage

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="modal-card modal-card-wide"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id={titleId} className="modal-title">
          {t('deleteComponent.title')}
        </h2>
        <p className="modal-subtitle">{component.name}</p>

        {warning ? (
          <>
            <p className="delete-impact-warning">{t('deleteComponent.warning')}</p>
            <ul className="linked-req-list">
              {impact.uncoveredRequirements.map((requirement) => (
                <li key={requirement.id} className="linked-req">
                  <span className="linked-req-category">
                    {translateOrSelf(t, 'category', requirement.category)}
                  </span>
                  <span className="linked-req-value">
                    {requirement.current_value?.trim() || t('common.dash')}
                  </span>
                </li>
              ))}
            </ul>
            {impact.uncoveredCategories.length > 0 ? (
              <div className="source-block">
                <p className="field-label">{t('deleteComponent.loseP0')}</p>
                <ul className="uncovered-category-list">
                  {impact.uncoveredCategories.map((category) => (
                    <li key={category}>
                      {translateOrSelf(t, 'category', category)}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            <div className="source-block">
              <p className="field-label">{t('deleteComponent.afterCoverage')}</p>
              <p className="coverage-subhead">
                {t('solution.p0Addressed', {
                  covered: impact.afterResponse.coveredCategories,
                  total: P0_CATEGORIES.length,
                })}
              </p>
              <p className="coverage-subhead">
                {t('solution.reqAddressed', {
                  addressed: impact.afterResponse.coveredRequirements,
                  total: impact.afterResponse.totalRequirements,
                })}
              </p>
            </div>
          </>
        ) : (
          <p className="modal-subtitle">{t('deleteComponent.noImpact')}</p>
        )}

        <div className="modal-actions">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            {t('common.cancel')}
          </button>
          <button type="button" className="btn btn-danger" onClick={onConfirm}>
            {warning ? t('deleteComponent.stillDelete') : t('deleteComponent.confirm')}
          </button>
        </div>
      </div>
    </div>
  )
}
