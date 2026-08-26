import { useLocale } from '../i18n'
import { P0_CATEGORIES, type Requirement } from '../types'
import { latestRequirementForCategory } from '../lib/format'
import { RequirementItem } from './RequirementItem'

type DiscoveryOverviewProps = {
  requirements: Requirement[]
  error: string | null
  onRetry: () => void
}

export function DiscoveryOverview({
  requirements,
  error,
  onRetry,
}: DiscoveryOverviewProps) {
  const { t } = useLocale()
  const allMissing =
    !error &&
    P0_CATEGORIES.every(
      (category) => latestRequirementForCategory(requirements, category) === null,
    )

  return (
    <section>
      <div className="section-header compact">
        <div>
          <h2 className="section-title">{t('overview.title')}</h2>
          <p className="section-subtitle">{t('overview.subtitle')}</p>
        </div>
      </div>

      {allMissing ? <p className="context-note">{t('overview.empty')}</p> : null}

      {error ? (
        <div className="panel-error">
          <div className="error-title">{t('overview.loadError')}</div>
          <button type="button" className="btn btn-secondary" onClick={onRetry}>
            {t('common.retry')}
          </button>
        </div>
      ) : (
        <div className="req-grid">
          {P0_CATEGORIES.map((category) => {
            const saved = latestRequirementForCategory(requirements, category)
            return (
              <RequirementItem
                key={category}
                category={category}
                status={saved?.status ?? 'missing'}
                currentValue={
                  saved?.current_value?.trim()
                    ? saved.current_value
                    : t('overview.notCaptured')
                }
              />
            )
          })}
        </div>
      )}
    </section>
  )
}
