import { translateOrSelf, useLocale } from '../i18n'

type RequirementItemProps = {
  category: string
  status: string
  currentValue: string
}

export function RequirementItem({
  category,
  status,
  currentValue,
}: RequirementItemProps) {
  const { t } = useLocale()
  const tone = ['confirmed', 'uncertain', 'missing', 'conflict'].includes(status)
    ? status
    : 'missing'

  return (
    <article className="req-item">
      <div className="req-item-top">
        <h3 className="req-category">{translateOrSelf(t, 'category', category)}</h3>
        <span className={`status-dot-label status-${tone}`}>
          <span className="status-dot" aria-hidden="true" />
          {translateOrSelf(t, 'status', status)}
        </span>
      </div>
      <p
        className={`req-value${currentValue === t('overview.notCaptured') ? ' is-empty' : ''}`}
      >
        {currentValue}
      </p>
    </article>
  )
}
