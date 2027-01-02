import { CircleQuestionMark } from 'lucide-react'
import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import css from './Hint.module.css'

const useTexts = defineTexts({ help: 'Что это?' }, { help: 'What is this?' })

/** Знак вопроса с пояснением. Открывается и мышкой, и пальцем. */
export function Hint({ children }: { children: ReactNode }) {
  const t = useTexts()
  const id = useId()
  const root = useRef<HTMLSpanElement>(null)
  const bubble = useRef<HTMLSpanElement>(null)
  const [isOpen, setIsOpen] = useState(false)
  const [shift, setShift] = useState(0)

  useLayoutEffect(() => {
    if (!isOpen || !bubble.current) return setShift(0)
    const { left, right } = bubble.current.getBoundingClientRect()
    const screen = document.documentElement.clientWidth // innerWidth на телефоне растёт вместе с тем, что вылезло
    setShift(Math.max(8 - left, 0) + Math.min(screen - 8 - right, 0)) // не даём вылезти за край экрана
  }, [isOpen])

  useEffect(() => {
    if (!isOpen) return
    const close = (event: Event) => {
      if (event instanceof KeyboardEvent ? event.key === 'Escape' : !root.current?.contains(event.target as Node)) setIsOpen(false)
    }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('pointerdown', close)
      document.removeEventListener('keydown', close)
    }
  }, [isOpen])

  return (
    <span className={css.hint} ref={root} onPointerLeave={(event) => event.pointerType === 'mouse' && setIsOpen(false)}>
      <button
        type="button"
        aria-label={t.help}
        aria-expanded={isOpen}
        aria-controls={id}
        onPointerEnter={(event) => event.pointerType === 'mouse' && setIsOpen(true)}
        onClick={() => setIsOpen((wasOpen) => !wasOpen || window.matchMedia('(hover: hover)').matches)}
      >
        <CircleQuestionMark size={15} />
      </button>
      {isOpen && (
        <span id={id} ref={bubble} role="tooltip" className={css.bubble} style={{ left: `calc(50% + ${shift}px)` }}>
          {children}
        </span>
      )}
    </span>
  )
}
