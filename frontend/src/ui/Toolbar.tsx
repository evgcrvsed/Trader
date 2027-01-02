import type { ReactNode } from 'react'

import css from './Toolbar.module.css'

/** Ряд над списком: поиск, фильтры, сортировка. */
export function Toolbar({ children }: { children: ReactNode }) {
  return <div className={css.toolbar}>{children}</div>
}

interface PickerProps<Value extends string> {
  label: string
  value: Value
  onChange: (value: Value) => void
  options: { value: Value; label: string }[]
}

/** Компактный выбор из списка: подпись видна внутри, отдельной строки не занимает. */
export function Picker<Value extends string>({ label, value, onChange, options }: PickerProps<Value>) {
  return (
    <label className={css.picker}>
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value as Value)}>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  )
}
