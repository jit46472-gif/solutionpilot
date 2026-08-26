import { useLocale } from '../i18n'

export type WorkspaceTab =
  | 'overview'
  | 'intelligence'
  | 'requirements'
  | 'readiness'
  | 'agent'

type WorkspaceTabsProps = {
  active: WorkspaceTab
  onChange: (tab: WorkspaceTab) => void
}

export function WorkspaceTabs({ active, onChange }: WorkspaceTabsProps) {
  const { t } = useLocale()

  return (
    <div className="workspace-tabs" role="tablist" aria-label={t('workspace.tabsAria')}>
      <button
        type="button"
        role="tab"
        aria-selected={active === 'overview'}
        className={`workspace-tab${active === 'overview' ? ' is-active' : ''}`}
        onClick={() => onChange('overview')}
      >
        {t('workspace.overview')}
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={active === 'intelligence'}
        className={`workspace-tab${active === 'intelligence' ? ' is-active' : ''}`}
        onClick={() => onChange('intelligence')}
      >
        {t('workspace.intelligence')}
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={active === 'requirements'}
        className={`workspace-tab${active === 'requirements' ? ' is-active' : ''}`}
        onClick={() => onChange('requirements')}
      >
        {t('workspace.requirements')}
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={active === 'readiness'}
        className={`workspace-tab${active === 'readiness' ? ' is-active' : ''}`}
        onClick={() => onChange('readiness')}
      >
        {t('workspace.readiness')}
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={active === 'agent'}
        className={`workspace-tab${active === 'agent' ? ' is-active' : ''}`}
        onClick={() => onChange('agent')}
      >
        {t('workspace.agent')}
      </button>
    </div>
  )
}
