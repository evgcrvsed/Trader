import { CircleCheck, CircleX, X } from 'lucide-react'
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import { Button } from './Button'
import css from './Toast.module.css'

const SHOWN = 5000

interface Message {
  id: number
  text: string
  isError: boolean
}

interface Toasts {
  show: (text: string) => void
  showError: (error: Error) => void
}

const ToastContext = createContext<Toasts | null>(null)
const useTexts = defineTexts(
  { close: 'Закрыть', failed: 'Не получилось. Кабинет не отвечает, проверь, запущен ли Docker' },
  { close: 'Close', failed: 'That did not work. The cabinet is not answering, check that Docker is running' },
)

/** Короткие сообщения поверх страницы: что получилось, а что нет. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const t = useTexts()
  const [messages, setMessages] = useState<Message[]>([])
  const remove = useCallback((id: number) => setMessages((all) => all.filter((message) => message.id !== id)), [])

  const toasts = useMemo<Toasts>(() => {
    const add = (text: string, isError: boolean) => {
      const id = Date.now() + Math.random()
      setMessages((all) => [...all.filter((message) => message.text !== text), { id, text, isError }])
      setTimeout(() => remove(id), isError ? SHOWN * 2 : SHOWN)
    }
    return { show: (text) => add(text, false), showError: (error) => add(error.message || t.failed, true) }
  }, [remove, t])

  return (
    <ToastContext value={toasts}>
      {children}
      <div className={css.list} role="status">
        {messages.map(({ id, text, isError }) => (
          <div key={id} className={`${css.toast} ${isError ? css.error : ''}`}>
            {isError ? <CircleX size={20} /> : <CircleCheck size={20} />}
            <span>{text}</span>
            <Button look="quiet" size="small" icon={X} aria-label={t.close} onClick={() => remove(id)} />
          </div>
        ))}
      </div>
    </ToastContext>
  )
}

export function useToast(): Toasts {
  const toasts = useContext(ToastContext)
  if (!toasts) throw new Error('ToastProvider не найден')
  return toasts
}
