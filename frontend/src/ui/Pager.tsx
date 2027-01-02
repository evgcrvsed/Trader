import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect, type RefObject } from 'react'

import { defineTexts, en, ru } from '@/i18n'

import { Button } from './Button'
import css from './Pager.module.css'

interface PagerProps {
  page: number
  size: number
  count: number
  onChange: (page: number) => void
  listRef?: RefObject<HTMLElement | null> // где начинается список, если над ним ещё много всего. Иначе листаем к верху страницы
}

const useTexts = defineTexts(
  { previous: 'Назад', next: 'Дальше', shown: (from: number, to: number, count: number) => `${ru.number(from)}–${ru.number(to)} из ${ru.number(count)}` },
  { previous: 'Back', next: 'Next', shown: (from: number, to: number, count: number) => `${en.number(from)}–${en.number(to)} of ${en.number(count)}` },
)

/** Листает страницы списка. Когда всё поместилось, не показывается. */
export function Pager({ page, size, count, onChange, listRef }: PagerProps) {
  const t = useTexts()
  const last = Math.max(Math.ceil(count / size), 1)
  const isPast = page > last // пока листали, список стал короче
  useEffect(() => {
    if (isPast) onChange(last)
  })
  if (isPast || count <= size) return null
  const open = (next: number) => {
    onChange(next)
    if (listRef?.current) listRef.current.scrollIntoView({ behavior: 'smooth' })
    else window.scrollTo({ top: 0, behavior: 'smooth' })
  }
  return (
    <nav className={css.pager}>
      <Button icon={ChevronLeft} aria-label={t.previous} disabled={page <= 1} onClick={() => open(page - 1)} />
      <span>{t.shown((page - 1) * size + 1, Math.min(page * size, count), count)}</span>
      <Button icon={ChevronRight} aria-label={t.next} disabled={page >= last} onClick={() => open(page + 1)} />
    </nav>
  )
}
