import { Building2, Compass, FileText, LayoutDashboard } from 'lucide-react'
import { useLocale } from '../i18n'
import type { NavId } from '../types'

type SidebarProps = {
  active: NavId
  onNavigate: (id: NavId) => void
}

export function Sidebar({ active, onNavigate }: SidebarProps) {
  const { locale, setLocale, t } = useLocale()

  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">
          <Compass size={16} strokeWidth={2.2} />
        </span>
        <span className="brand-text">{t('nav.productName')}</span>
      </div>

      <nav aria-label={t('nav.primary')}>
        <div className="nav-group">
          <div className="nav-label">{t('nav.overview')}</div>
          <button
            type="button"
            className={`nav-item${active === 'dashboard' ? ' is-active' : ''}`}
            onClick={() => onNavigate('dashboard')}
          >
            <LayoutDashboard size={16} strokeWidth={1.8} />
            {t('nav.dashboard')}
          </button>
        </div>

        <div className="nav-group">
          <div className="nav-label">{t('nav.workspace')}</div>
          <button
            type="button"
            className={`nav-item${active === 'customers' ? ' is-active' : ''}`}
            onClick={() => onNavigate('customers')}
          >
            <Building2 size={16} strokeWidth={1.8} />
            {t('nav.customers')}
          </button>
          <button
            type="button"
            className={`nav-item${active === 'documents' ? ' is-active' : ''}`}
            onClick={() => onNavigate('documents')}
          >
            <FileText size={16} strokeWidth={1.8} />
            {t('nav.documents')}
          </button>
        </div>
      </nav>

      <div className="sidebar-footer">
        <div className="sidebar-footer-title">{t('nav.productName')}</div>
        <div className="sidebar-footer-meta">{t('nav.mvp')}</div>
        <div className="locale-switch" role="group" aria-label={t('locale.switcher')}>
          <button
            type="button"
            className={`locale-btn${locale === 'zh' ? ' is-active' : ''}`}
            onClick={() => setLocale('zh')}
          >
            {t('locale.zh')}
          </button>
          <span className="locale-sep" aria-hidden="true">
            |
          </span>
          <button
            type="button"
            className={`locale-btn${locale === 'en' ? ' is-active' : ''}`}
            onClick={() => setLocale('en')}
          >
            {t('locale.en')}
          </button>
        </div>
      </div>
    </aside>
  )
}
