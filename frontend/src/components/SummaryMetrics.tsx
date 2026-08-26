import { useLocale } from '../i18n'

type SummaryMetricsProps = {
  totalCustomers: number | null
  activeDiscovery: number | null
  readyForSolutionDesign: number | null
}

export function SummaryMetrics({
  totalCustomers,
  activeDiscovery,
  readyForSolutionDesign,
}: SummaryMetricsProps) {
  const { t } = useLocale()

  return (
    <section className="summary-strip" aria-label={t('dashboard.summaryAria')}>
      <div className="metric">
        <div className="metric-label">{t('dashboard.totalCustomers')}</div>
        <div className="metric-value">
          {totalCustomers === null ? t('common.dash') : totalCustomers}
        </div>
      </div>
      <div className="metric">
        <div className="metric-label">{t('dashboard.activeDiscovery')}</div>
        <div className="metric-value">
          {activeDiscovery === null ? t('common.dash') : activeDiscovery}
        </div>
      </div>
      <div className="metric">
        <div className="metric-label">{t('dashboard.readyForSolution')}</div>
        <div className="metric-value">
          {readyForSolutionDesign === null
            ? t('common.dash')
            : readyForSolutionDesign}
        </div>
      </div>
    </section>
  )
}
