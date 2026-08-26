import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'
import { en } from './en'
import {
  DEFAULT_LOCALE,
  LOCALE_STORAGE_KEY,
  type Locale,
  type Vars,
} from './types'
import { zh, type Messages } from './zh'

const catalogs: Record<Locale, Messages> = { zh, en }

function readStoredLocale(): Locale {
  try {
    const stored = window.localStorage.getItem(LOCALE_STORAGE_KEY)
    if (stored === 'en' || stored === 'zh') {
      return stored
    }
  } catch {
    // ignore
  }
  return DEFAULT_LOCALE
}

function persistLocale(locale: Locale) {
  try {
    window.localStorage.setItem(LOCALE_STORAGE_KEY, locale)
  } catch {
    // ignore
  }
}

export function lookupMessage(messages: Messages, key: string): string {
  const parts = key.split('.')
  let current: unknown = messages
  for (const part of parts) {
    if (typeof current !== 'object' || current === null || !(part in current)) {
      return key
    }
    current = (current as Record<string, unknown>)[part]
  }
  return typeof current === 'string' ? current : key
}

export function interpolate(template: string, vars?: Vars): string {
  if (!vars) {
    return template
  }
  return template.replace(/\{(\w+)\}/g, (_, name: string) =>
    Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : `{${name}}`,
  )
}

type LocaleContextValue = {
  locale: Locale
  setLocale: (locale: Locale) => void
  t: (key: string, vars?: Vars) => string
}

const LocaleContext = createContext<LocaleContextValue | null>(null)

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(readStoredLocale)

  const value = useMemo<LocaleContextValue>(() => {
    const messages = catalogs[locale]
    return {
      locale,
      setLocale: (next) => {
        setLocaleState(next)
        persistLocale(next)
      },
      t: (key, vars) => interpolate(lookupMessage(messages, key), vars),
    }
  }, [locale])

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>
}

export function useLocale() {
  const context = useContext(LocaleContext)
  if (!context) {
    throw new Error('useLocale must be used within LocaleProvider')
  }
  return context
}

export function translateOrSelf(
  t: (key: string, vars?: Vars) => string,
  prefix: string,
  value: string,
): string {
  const key = `${prefix}.${value}`
  const label = t(key)
  return label === key ? value : label
}

export function getStoredLocale(): Locale {
  if (typeof window === 'undefined') {
    return DEFAULT_LOCALE
  }
  return readStoredLocale()
}
