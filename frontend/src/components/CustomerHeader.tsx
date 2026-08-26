import { Link } from 'react-router-dom'
import { translateOrSelf, useLocale } from '../i18n'
import type { Customer } from '../types'

type CustomerHeaderProps = {
  customer: Customer
  readinessStatus?: 'ready' | 'not_ready' | null
}

export function CustomerHeader({
  customer,
  readinessStatus,
}: CustomerHeaderProps) {
  const { t } = useLocale()

  return (
    <header className="workspace-header">
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <Link to="/">{t('workspace.breadcrumbCustomers')}</Link>
        <span className="breadcrumb-sep" aria-hidden="true">
          /
        </span>
        <span>{customer.name}</span>
      </nav>

      <div className="workspace-header-row">
        <div>
          <h1 className="workspace-title">{customer.name}</h1>
          {customer.industry ? (
            <div className="workspace-industry">{customer.industry}</div>
          ) : null}
          <p className="workspace-background">
            {customer.background || t('customers.noBackground')}
          </p>
        </div>
        {readinessStatus ? (
          <span
            className={`status-pill status-pill-${readinessStatus === 'ready' ? 'ready' : 'blocked'}`}
          >
            {translateOrSelf(t, 'status', readinessStatus)}
          </span>
        ) : null}
      </div>
    </header>
  )
}
