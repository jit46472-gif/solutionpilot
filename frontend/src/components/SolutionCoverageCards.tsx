import { translateOrSelf, useLocale } from '../i18n'
import { P0_CATEGORIES } from '../types'
import type { CapabilityMatchSummary } from '../types'
import type { CoverageResult } from '../lib/solutionCoverage'

type SolutionCoverageCardsProps = {
  response: CoverageResult | null
  tracesUnknown?: boolean
  capability: CapabilityMatchSummary | null
}

export function SolutionCoverageCards({
  response,
  tracesUnknown = false,
  capability,
}: SolutionCoverageCardsProps) {
  const { t } = useLocale()

  return (
    <>
      <section className="coverage-card">
        <p className="field-label">{t('solution.responseTitle')}</p>
        {tracesUnknown || response === null ? (
          <p className="coverage-subhead">{t('solution.tracesUnknown')}</p>
        ) : (
          <>
            <p className="coverage-headline">
              {t('solution.p0Addressed', {
                covered: response.coveredCategories,
                total: P0_CATEGORIES.length,
              })}
            </p>
            <p className="coverage-subhead">
              {t('solution.reqAddressed', {
                addressed: response.coveredRequirements,
                total: response.totalRequirements,
              })}
            </p>
            <ul className="coverage-list">
              {response.categories.map((item) => (
                <li key={item.category}>
                  <span>{translateOrSelf(t, 'category', item.category)}</span>
                  <span
                    className={`status-dot-label ${item.covered ? 'status-confirmed' : 'status-missing'}`}
                  >
                    <span className="status-dot" aria-hidden="true" />
                    {item.covered
                      ? t('solution.addressed')
                      : t('solution.notAddressed')}
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
      <section className="coverage-card">
        <p className="field-label">{t('solution.validationTitle')}</p>
        {capability ? (
          <p className="coverage-headline">
            {t('solution.validationCounts', {
              supported: capability.supported,
              partial: capability.partially_supported,
              unverified: capability.unverified,
              gap: capability.gap,
            })}
          </p>
        ) : (
          <p className="coverage-subhead">{t('solution.validationUnknown')}</p>
        )}
      </section>
    </>
  )
}
