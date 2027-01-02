import type { CSSProperties } from 'react'

import css from './Logo.module.css'
import { GRAINS, makeScratches, makeSpecks, STEM, TIP, WORD, WORD_WIDTH } from './shapes'

const PARTS = [TIP, ...GRAINS]
const EAR_SPECKS = makeSpecks(7, 46, 200, 380, 4.5)
const WORD_SPECKS = makeSpecks(21, 70, WORD_WIDTH, 80, 3)
const SCRATCHES = makeScratches(5, 26, WORD_WIDTH, 80)
const SPARKS = Array.from({ length: 18 }, (_, index) => index * 20)
const LOWEST_ROW = 2 // нижние зёрна темнее: на них лежит надпись

interface LogoProps {
  width: number
  isAssembling?: boolean // части слетаются, иначе логотип уже собран
}

/** Большой логотип: колос и надпись. */
export function Logo({ width, isAssembling }: LogoProps) {
  return (
    <svg className={`${css.logo} ${isAssembling ? css.assembling : ''}`} viewBox="-122 -24 444 548" width={width} role="img" aria-label="ASFExtended">
      <defs>
        <clipPath id="ear">
          {PARTS.map((part, index) => (
            <path key={index} d={part.path} transform={part.transform} />
          ))}
        </clipPath>
        <mask id="worn">
          <rect x="-10" y="-10" width={WORD_WIDTH + 20} height="100" fill="#fff" />
          {WORD_SPECKS.map((speck, index) => (
            <circle key={index} cx={speck.x} cy={speck.y} r={speck.size} opacity={speck.opacity} />
          ))}
          {SCRATCHES.map((scratch, index) => (
            <path key={index} d={scratch.path} stroke="#000" strokeWidth={scratch.thickness} opacity={scratch.opacity} />
          ))}
        </mask>
      </defs>

      <g className={css.ear}>
        <path className={css.stem} d={STEM} />
        {PARTS.map((part, index) => (
          <g
            key={index}
            className={css.part}
            style={{ '--x': `${part.from[0]}px`, '--y': `${part.from[1]}px`, '--turn': `${part.from[2]}deg`, '--order': part.order } as CSSProperties}
          >
            <path d={part.path} transform={part.transform} className={Math.ceil(index / 2) > LOWEST_ROW ? css.shaded : undefined} />
          </g>
        ))}
      </g>
      <g className={css.specks} clipPath="url(#ear)">
        {EAR_SPECKS.map((speck, index) => (
          <circle key={index} cx={speck.x} cy={speck.y} r={speck.size} opacity={speck.opacity} />
        ))}
      </g>

      {isAssembling && (
        <g className={css.sparks}>
          {SPARKS.map((angle, index) => (
            <line key={angle} x1="0" y1="-60" x2="0" y2="-78" style={{ '--angle': `${angle}deg`, '--far': `${-130 - (index % 3) * 45}px` } as CSSProperties} />
          ))}
        </g>
      )}

      <g transform={`translate(${100 - WORD_WIDTH * 0.43} 330) scale(0.86)`}>
        <g className={css.word} mask="url(#worn)">
          {WORD.map((letter, index) => (
            <g key={index} transform={`translate(${letter.x} 0)`}>
              <path className={css.letter} d={letter.path} fillRule="evenodd" style={{ '--order': index } as CSSProperties} />
            </g>
          ))}
        </g>
      </g>
    </svg>
  )
}
