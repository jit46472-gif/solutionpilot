import type { Requirement } from '../types'
import { type Locale } from '../i18n/types'

export function formatUpdatedAt(
  value?: string | null,
  locale: Locale = 'zh',
): string {
  if (!value) {
    return '—'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return '—'
  }

  if (locale === 'zh') {
    return new Intl.DateTimeFormat('zh-CN', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    }).format(date)
  }

  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).slice(0, 2)
  return parts.map((part) => part[0]?.toUpperCase() ?? '').join('')
}

export function latestRequirementForCategory(
  requirements: Requirement[],
  category: string,
): Requirement | null {
  const matches = requirements.filter((item) => item.category === category)
  if (matches.length === 0) {
    return null
  }

  return matches.reduce((latest, item) => {
    const latestTime = new Date(latest.updated_at || latest.created_at).getTime()
    const itemTime = new Date(item.updated_at || item.created_at).getTime()
    if (itemTime > latestTime) {
      return item
    }
    if (itemTime === latestTime && item.id > latest.id) {
      return item
    }
    return latest
  })
}

export function formatHistoryDate(
  value?: string | null,
  locale: Locale = 'zh',
): string {
  if (!value) {
    return '—'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return '—'
  }

  if (locale === 'zh') {
    return new Intl.DateTimeFormat('zh-CN', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    }).format(date)
  }

  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

export function formatDateTime(
  value?: string | null,
  locale: Locale = 'zh',
): string {
  if (!value) {
    return '—'
  }

  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return '—'
  }

  if (locale === 'zh') {
    return new Intl.DateTimeFormat('zh-CN', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(date)
  }

  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}
