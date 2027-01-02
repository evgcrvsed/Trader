import { Search, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { defineTexts } from '@/i18n'

import css from './SearchField.module.css'

const PAUSE = 300 // ищем, когда перестали печатать

const useTexts = defineTexts({ search: 'Поиск по названию', clear: 'Очистить' }, { search: 'Search by name', clear: 'Clear' })

interface SearchFieldProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
}

export function SearchField({ value, onChange, placeholder }: SearchFieldProps) {
  const t = useTexts()
  const [text, setText] = useState(value)
  const sent = useRef(value) // что уже отдали странице
  useEffect(() => {
    if (text === sent.current) return
    const timer = setTimeout(() => {
      sent.current = text
      onChange(text)
    }, PAUSE)
    return () => clearTimeout(timer)
  }, [text])
  useEffect(() => {
    if (value.trim() === sent.current.trim()) return
    sent.current = value
    setText(value) // поиск поменяли снаружи, например сбросили все фильтры
  }, [value])

  return (
    <div className={css.search}>
      <Search size={18} aria-hidden />
      <input type="search" enterKeyHint="search" placeholder={placeholder ?? t.search} aria-label={placeholder ?? t.search} value={text} onChange={(event) => setText(event.target.value)} />
      {text && (
        <button type="button" aria-label={t.clear} onClick={() => setText('')}>
          <X size={16} />
        </button>
      )}
    </div>
  )
}
