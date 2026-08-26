export type Locale = 'zh' | 'en'

export type Vars = Record<string, string | number>

export const LOCALE_STORAGE_KEY = 'solutionpilot.locale'
export const DEFAULT_LOCALE: Locale = 'zh'
