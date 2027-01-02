import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

import { formats, type Format, type Language } from './format'

const SAVED = 'language'

interface LanguageState {
  language: Language
  setLanguage: (language: Language) => void
}

const LanguageContext = createContext<LanguageState | null>(null)

/** До входа язык берём тот, что выбрали в этом браузере, а если не выбирали, то язык самого браузера. */
function guessLanguage(): Language {
  const saved = localStorage.getItem(SAVED)
  if (saved === 'ru' || saved === 'en') return saved
  return navigator.language.startsWith('ru') ? 'ru' : 'en'
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguage] = useState(guessLanguage)

  useEffect(() => {
    localStorage.setItem(SAVED, language)
    document.documentElement.lang = language
  }, [language])

  const state = useMemo(() => ({ language, setLanguage }), [language])
  return <LanguageContext value={state}>{children}</LanguageContext>
}

export function useLanguage(): LanguageState {
  const state = useContext(LanguageContext)
  if (!state) throw new Error('LanguageProvider не найден')
  return state
}

export function useFormat(): Format {
  return formats[useLanguage().language]
}

/**
 * Тексты компонента на двух языках. Лежат рядом с ним, а если перевода не хватает, проект не соберётся.
 *
 *   const useTexts = defineTexts({ title: 'Продажа' }, { title: 'Selling' })
 *   const t = useTexts()
 */
export function defineTexts<T>(russian: T, english: NoInfer<T>): () => T {
  return function useTexts() {
    return useLanguage().language === 'ru' ? russian : english
  }
}
