import { Filter, Search } from 'lucide-react'
import { useState } from 'react'
import { useLocale } from '../i18n'
import type { Customer } from '../types'
import { CustomerRow } from './CustomerRow'

type CustomerListProps = {
  customers: Customer[]
  query: string
  onQueryChange: (value: string) => void
  loading: boolean
  error: string | null
  onRetry: () => void
  onDeleteCustomer: (customer: Customer) => void
}

export function CustomerList({
  customers,
  query,
  onQueryChange,
  loading,
  error,
  onRetry,
  onDeleteCustomer,
}: CustomerListProps) {
  const { t } = useLocale()
  const [openMenuId, setOpenMenuId] = useState<number | null>(null)
  const filtered = customers.filter((customer) => {
    const haystack = `${customer.name} ${customer.industry ?? ''} ${customer.background ?? ''}`.toLowerCase()
    return haystack.includes(query.trim().toLowerCase())
  })

  return (
    <section id="customers">
      <div className="section-header">
        <div>
          <h2 className="section-title">{t('customers.title')}</h2>
          <p className="section-subtitle">{t('customers.subtitle')}</p>
        </div>
        <div className="search-wrap">
          <label className="search-field">
            <Search size={15} />
            <input
              type="search"
              placeholder={t('customers.search')}
              value={query}
              onChange={(event) => onQueryChange(event.target.value)}
            />
          </label>
          <button type="button" className="filter-btn" aria-label={t('common.filter')}>
            <Filter size={15} />
          </button>
        </div>
      </div>

      <div className="list-card">
        <div className="list-head">
          <span>{t('customers.colCustomer')}</span>
          <span>{t('customers.colIndustry')}</span>
          <span>{t('customers.colDiscovery')}</span>
          <span className="col-updated">{t('customers.colUpdated')}</span>
          <span className="col-action" />
        </div>

        {loading ? <SkeletonRows /> : null}

        {!loading && error ? (
          <div className="error-state">
            <div className="error-title">{t('customers.loadErrorTitle')}</div>
            <p className="error-copy">{t('customers.loadErrorCopy')}</p>
            <button type="button" className="btn btn-secondary" onClick={onRetry}>
              {t('common.retry')}
            </button>
          </div>
        ) : null}

        {!loading && !error && filtered.length === 0 ? (
          <div className="empty-state">
            <div className="empty-title">
              {query.trim()
                ? t('customers.noMatchTitle')
                : t('customers.emptyTitle')}
            </div>
            <p className="empty-copy">
              {query.trim()
                ? t('customers.noMatchCopy')
                : t('customers.emptyCopy')}
            </p>
          </div>
        ) : null}

        {!loading && !error
          ? filtered.map((customer) => (
              <CustomerRow
                key={customer.id}
                customer={customer}
                menuOpen={openMenuId === customer.id}
                onToggleMenu={() =>
                  setOpenMenuId((current) =>
                    current === customer.id ? null : customer.id,
                  )
                }
                onCloseMenu={() => setOpenMenuId(null)}
                onDelete={() => onDeleteCustomer(customer)}
              />
            ))
          : null}
      </div>
    </section>
  )
}

function SkeletonRows() {
  return (
    <>
      {Array.from({ length: 4 }).map((_, index) => (
        <div className="skeleton-row" key={index}>
          <div className="customer-identity">
            <span className="skel skel-avatar" />
            <span className="skel skel-wide" />
          </div>
          <span className="skel skel-mid" />
          <span className="skel skel-mid" />
          <span className="skel skel-short col-updated" />
          <span className="skel skel-short col-action" />
        </div>
      ))}
    </>
  )
}
