import { ArrowRight, MoreHorizontal } from 'lucide-react'
import { useEffect, useLayoutEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { Link, useNavigate } from 'react-router-dom'
import { useLocale } from '../i18n'
import type { Customer } from '../types'
import { formatUpdatedAt, initials } from '../lib/format'

type CustomerRowProps = {
  customer: Customer
  menuOpen: boolean
  onToggleMenu: () => void
  onCloseMenu: () => void
  onDelete: () => void
}

export function CustomerRow({
  customer,
  menuOpen,
  onToggleMenu,
  onCloseMenu,
  onDelete,
}: CustomerRowProps) {
  const navigate = useNavigate()
  const { t, locale } = useLocale()
  const buttonRef = useRef<HTMLButtonElement | null>(null)
  const menuRef = useRef<HTMLDivElement | null>(null)

  useLayoutEffect(() => {
    if (!menuOpen) {
      return
    }

    function placeMenu() {
      const button = buttonRef.current
      const menu = menuRef.current
      if (!button || !menu) {
        return
      }

      const buttonRect = button.getBoundingClientRect()
      const menuRect = menu.getBoundingClientRect()
      const gap = 4
      const viewportPad = 8
      const spaceBelow = window.innerHeight - buttonRect.bottom
      const openUpward = spaceBelow < menuRect.height + gap + viewportPad
      let top = openUpward
        ? buttonRect.top - menuRect.height - gap
        : buttonRect.bottom + gap
      top = Math.max(
        viewportPad,
        Math.min(top, window.innerHeight - menuRect.height - viewportPad),
      )
      let left = buttonRect.right - menuRect.width
      left = Math.max(
        viewportPad,
        Math.min(left, window.innerWidth - menuRect.width - viewportPad),
      )
      menu.style.top = `${top}px`
      menu.style.left = `${left}px`
      menu.style.visibility = 'visible'
    }

    placeMenu()
    window.addEventListener('resize', placeMenu)
    window.addEventListener('scroll', placeMenu, true)
    return () => {
      window.removeEventListener('resize', placeMenu)
      window.removeEventListener('scroll', placeMenu, true)
    }
  }, [menuOpen])

  useEffect(() => {
    if (!menuOpen) {
      return
    }
    function onPointerDown(event: PointerEvent) {
      const target = event.target as Node
      if (
        buttonRef.current?.contains(target) ||
        menuRef.current?.contains(target)
      ) {
        return
      }
      onCloseMenu()
    }
    document.addEventListener('pointerdown', onPointerDown)
    return () => document.removeEventListener('pointerdown', onPointerDown)
  }, [menuOpen, onCloseMenu])

  return (
    <div className="customer-row">
      <div className="customer-identity">
        <span className="avatar" aria-hidden="true">
          {initials(customer.name)}
        </span>
        <div className="customer-copy">
          <div className="customer-name">{customer.name}</div>
          <div className="customer-background">
            {customer.background || t('customers.noBackground')}
          </div>
        </div>
      </div>
      <div>
        {customer.industry ? (
          <span className="badge">{customer.industry}</span>
        ) : (
          <span className="muted">{t('common.dash')}</span>
        )}
      </div>
      <div className="muted">{t('customers.workspaceCreated')}</div>
      <div className="muted col-updated">
        {formatUpdatedAt(customer.updated_at || customer.created_at, locale)}
      </div>
      <div className="row-action col-action">
        <Link to={`/customers/${customer.id}`} className="open-workspace">
          {t('customers.openWorkspace')}
          <ArrowRight size={14} />
        </Link>
        <div className="more-wrap">
          <button
            type="button"
            className="more-btn"
            ref={buttonRef}
            aria-label={t('common.more')}
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            onClick={(event) => {
              event.stopPropagation()
              onToggleMenu()
            }}
          >
            <MoreHorizontal size={16} />
          </button>
          {menuOpen
            ? createPortal(
                <div className="more-menu" role="menu" ref={menuRef}>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      onCloseMenu()
                      navigate(`/customers/${customer.id}`)
                    }}
                  >
                    {t('customers.openWorkspace')}
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    className="is-danger"
                    onClick={() => {
                      onCloseMenu()
                      onDelete()
                    }}
                  >
                    {t('customers.deleteCustomer')}
                  </button>
                </div>,
                document.body,
              )
            : null}
        </div>
      </div>
    </div>
  )
}
