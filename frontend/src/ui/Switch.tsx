import type { ReactNode } from 'react'

import css from './Switch.module.css'

interface SwitchProps {
  isOn: boolean
  onChange: (isOn: boolean) => void
  label: ReactNode
  hint?: ReactNode
  disabled?: boolean
  isLabelHidden?: boolean // подпись прочитает только программа для незрячих
}

/** Выключатель. Срабатывает сразу или вместе с формой, где стоит. */
export function Switch({ isOn, onChange, label, hint, disabled, isLabelHidden }: SwitchProps) {
  return (
    <label className={css.switch}>
      <input type="checkbox" role="switch" checked={isOn} disabled={disabled} onChange={(event) => onChange(event.target.checked)} />
      <span className={css.track} aria-hidden />
      <span className={isLabelHidden ? css.hidden : css.text}>
        {label}
        {hint && <span className={css.hint}>{hint}</span>}
      </span>
    </label>
  )
}
