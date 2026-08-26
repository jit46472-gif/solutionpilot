import { Plus } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getCustomers, getDashboardMetrics } from '../api/client'
import { useLocale } from '../i18n'
import type { Customer, DashboardMetrics } from '../types'
import { CustomerList } from './CustomerList'
import { DeleteCustomerDialog } from './DeleteCustomerDialog'
import { NewCustomerModal } from './NewCustomerModal'
import { SummaryMetrics } from './SummaryMetrics'

export function Dashboard() {
  const navigate = useNavigate()
  const { t } = useLocale()
  const [customers, setCustomers] = useState<Customer[]>([])
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null)
  const [query, setQuery] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [modalOpen, setModalOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<Customer | null>(null)

  const loadDashboard = useCallback(async (options?: { showListLoading?: boolean }) => {
    if (options?.showListLoading !== false) {
      setLoading(true)
    }
    setError(null)
    const [customersResult, metricsResult] = await Promise.allSettled([
      getCustomers(),
      getDashboardMetrics(),
    ])

    if (customersResult.status === 'fulfilled') {
      setCustomers(customersResult.value)
    } else {
      setCustomers([])
      setError(t('errors.loadCustomers'))
    }

    if (metricsResult.status === 'fulfilled') {
      setMetrics(metricsResult.value)
    } else {
      setMetrics(null)
    }

    setLoading(false)
  }, [])

  useEffect(() => {
    void loadDashboard()
  }, [loadDashboard])

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <div className="eyebrow">{t('dashboard.eyebrow')}</div>
          <h1 className="page-title">{t('dashboard.title')}</h1>
          <p className="page-subtitle">{t('dashboard.subtitle')}</p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setModalOpen(true)}
        >
          <Plus size={15} />
          {t('dashboard.newCustomer')}
        </button>
      </header>

      <SummaryMetrics
        totalCustomers={
          loading
            ? null
            : (metrics?.total_customers ?? (error ? null : customers.length))
        }
        activeDiscovery={loading ? null : (metrics?.active_discovery ?? null)}
        readyForSolutionDesign={
          loading ? null : (metrics?.ready_for_solution_design ?? null)
        }
      />
      <CustomerList
        customers={customers}
        query={query}
        onQueryChange={setQuery}
        loading={loading}
        error={error}
        onRetry={() => {
          void loadDashboard()
        }}
        onDeleteCustomer={setDeleteTarget}
      />

      {modalOpen ? (
        <NewCustomerModal
          onClose={() => setModalOpen(false)}
          onCreated={(customer) => {
            setCustomers((current) => [
              customer,
              ...current.filter((item) => item.id !== customer.id),
            ])
            setModalOpen(false)
            navigate(`/customers/${customer.id}`)
          }}
        />
      ) : null}

      {deleteTarget ? (
        <DeleteCustomerDialog
          customer={deleteTarget}
          onClose={() => setDeleteTarget(null)}
          onDeleted={() => {
            const deletedId = deleteTarget.id
            setDeleteTarget(null)
            setCustomers((current) =>
              current.filter((item) => item.id !== deletedId),
            )
            void loadDashboard({ showListLoading: false })
          }}
        />
      ) : null}
    </div>
  )
}
