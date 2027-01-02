import type { CSSProperties } from 'react'

import css from './Ear.module.css'
import { GRAINS, STEM, TIP } from './shapes'

/** Колос без надписи: значок в меню и «загружаю». isLoading — зёрна по очереди загораются. */
export function Ear({ size = 28, isLoading }: { size?: number; isLoading?: boolean }) {
  return (
    <svg className={`${css.ear} ${isLoading ? css.loading : ''}`} viewBox="0 -6 200 440" height={size} width={(size * 200) / 440} aria-hidden>
      <path d={STEM} clipPath="inset(0 0 90px 0)" />
      {[TIP, ...GRAINS].map((part, index) => (
        <g key={index} style={{ '--x': `${part.from[0] / 5}px`, '--y': `${part.from[1] / 8}px`, '--order': part.order } as CSSProperties}>
          <path d={part.path} transform={part.transform} />
        </g>
      ))}
    </svg>
  )
}
