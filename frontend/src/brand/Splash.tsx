import { useEffect, useState, type ReactNode } from 'react'

import { Logo } from './Logo'
import css from './Splash.module.css'

const SHOWN = 1750 // сборка логотипа и мгновение, чтобы на него посмотреть
const FADE = 320

/** Заставка при заходе. Кабинет в это время уже загружается под ней, а щелчок её пропускает. */
export function Splash({ children }: { children: ReactNode }) {
  const [state, setState] = useState<'shown' | 'leaving' | 'gone'>('shown')

  useEffect(() => {
    const timer = state === 'shown' ? setTimeout(() => setState('leaving'), SHOWN) : setTimeout(() => setState('gone'), FADE)
    return () => clearTimeout(timer)
  }, [state])

  return (
    <>
      {children}
      {state !== 'gone' && (
        <div className={`${css.splash} ${state === 'leaving' ? css.leaving : ''}`} onClick={() => setState('leaving')} aria-hidden>
          <Logo width={300} isAssembling />
        </div>
      )}
    </>
  )
}
