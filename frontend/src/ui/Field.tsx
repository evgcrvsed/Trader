import { ChevronDown, Eye, EyeOff } from 'lucide-react'
import { useEffect, useId, useState, type ComponentProps, type ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import css from './Field.module.css'

interface FieldProps {
  label: ReactNode
  hint?: ReactNode
  error?: string
  className?: string
}

interface ShellProps extends FieldProps {
  id: string
  children: ReactNode
}

function Shell({ id, label, hint, error, className, children }: ShellProps) {
  return (
    <div className={[css.field, error && css.wrong, className].filter(Boolean).join(' ')}>
      <label htmlFor={id}>{label}</label>
      <div className={css.control}>{children}</div>
      {error ? <p className={css.error}>{error}</p> : hint && <p className={css.hint}>{hint}</p>}
    </div>
  )
}

type TextFieldProps = FieldProps & { value: string; onChange: (value: string) => void } & Omit<ComponentProps<'input'>, 'value' | 'onChange'>

export function TextField({ label, hint, error, className, value, onChange, ...rest }: TextFieldProps) {
  const id = useId()
  return (
    <Shell {...{ id, label, hint, error, className }}>
      <input id={id} type="text" autoComplete="off" {...rest} value={value} aria-invalid={Boolean(error)} onChange={(event) => onChange(event.target.value)} />
    </Shell>
  )
}

const usePasswordTexts = defineTexts({ show: 'Показать', hide: 'Скрыть' }, { show: 'Show', hide: 'Hide' })

export function PasswordField({ label, hint, error, className, value, onChange, ...rest }: TextFieldProps) {
  const id = useId()
  const t = usePasswordTexts()
  const [isVisible, setIsVisible] = useState(false)
  const Icon = isVisible ? EyeOff : Eye
  return (
    <Shell {...{ id, label, hint, error, className }}>
      <input
        id={id}
        autoComplete="off"
        {...rest}
        type={isVisible ? 'text' : 'password'}
        value={value}
        aria-invalid={Boolean(error)}
        onChange={(event) => onChange(event.target.value)}
      />
      <button type="button" className={css.eye} aria-label={isVisible ? t.hide : t.show} onClick={() => setIsVisible(!isVisible)}>
        <Icon size={18} />
      </button>
    </Shell>
  )
}

type NumberFieldProps = FieldProps & {
  value: number | null
  onChange: (value: number | null) => void // null — поле пустое или в нём не число
  unit?: string
  scale?: number // во сколько раз хранимое число больше показанного: 100 для денег
  placeholder?: string
}

/** Число. Пока печатают, показываем ровно то, что напечатано. */
export function NumberField({ label, hint, error, className, value, onChange, unit, scale = 1, placeholder }: NumberFieldProps) {
  const id = useId()
  const show = (number: number | null) => (number === null || Number.isNaN(number) ? '' : String(number / scale).replace('.', ','))
  const read = (text: string) => {
    const number = Number(text.replace(/\s/g, '').replace(',', '.'))
    const whole = Math.round(number * scale)
    return text.trim() && Math.abs(number * scale - whole) < 1e-6 ? whole : null // «1,5» там, где нужно целое, не округляем молча
  }
  const [text, setText] = useState(() => show(value))
  useEffect(() => {
    if (read(text) !== value) setText(show(value)) // значение поменяли снаружи, например отменили правки
  }, [value])

  return (
    <Shell {...{ id, label, hint, error, className }}>
      <input
        id={id}
        inputMode="decimal"
        autoComplete="off"
        placeholder={placeholder}
        value={text}
        aria-invalid={Boolean(error)}
        onChange={(event) => {
          setText(event.target.value)
          onChange(read(event.target.value))
        }}
      />
      {unit && <span className={css.unit}>{unit}</span>}
    </Shell>
  )
}

/** Деньги: в поле рубли, в value копейки. */
export function MoneyField(props: Omit<NumberFieldProps, 'unit' | 'scale'>) {
  return <NumberField {...props} unit="₽" scale={100} />
}

type SelectFieldProps = FieldProps & {
  value: string
  onChange: (value: string) => void
  options: { value: string; label: string }[]
}

export function SelectField({ label, hint, error, className, value, onChange, options }: SelectFieldProps) {
  const id = useId()
  return (
    <Shell {...{ id, label, hint, error, className }}>
      <select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <ChevronDown className={css.arrow} size={18} aria-hidden />
    </Shell>
  )
}

type TextAreaProps = FieldProps & { value: string; onChange: (value: string) => void } & Omit<ComponentProps<'textarea'>, 'value' | 'onChange'>

export function TextArea({ label, hint, error, className, value, onChange, ...rest }: TextAreaProps) {
  const id = useId()
  return (
    <Shell {...{ id, label, hint, error, className }}>
      <textarea id={id} spellCheck={false} {...rest} value={value} aria-invalid={Boolean(error)} onChange={(event) => onChange(event.target.value)} />
    </Shell>
  )
}

/** Поля формы в две колонки, на телефоне в одну. */
export function FieldGrid({ children }: { children: ReactNode }) {
  return <div className={css.grid}>{children}</div>
}
