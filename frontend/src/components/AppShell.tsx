import { useLocation, useNavigate } from 'react-router-dom'
import { type ReactNode } from 'react'
import type { NavId } from '../types'
import { Sidebar } from './Sidebar'

type AppShellProps = {
  children: ReactNode
}

export function AppShell({ children }: AppShellProps) {
  const location = useLocation()
  const navigate = useNavigate()
  const active: NavId = location.pathname.startsWith('/customers')
    ? 'customers'
    : location.pathname.startsWith('/documents')
      ? 'documents'
      : 'dashboard'

  const handleNavigate = (id: NavId) => {
    if (id === 'dashboard') {
      navigate('/')
      return
    }
    if (id === 'documents') {
      navigate('/documents')
      return
    }
    if (id === 'customers') {
      if (location.pathname === '/') {
        document.getElementById('customers')?.scrollIntoView({
          behavior: 'smooth',
          block: 'start',
        })
        return
      }
      navigate('/')
    }
  }

  return (
    <div className="app-shell">
      <Sidebar active={active} onNavigate={handleNavigate} />
      <main className="app-main">{children}</main>
    </div>
  )
}
