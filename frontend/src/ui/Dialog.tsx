import { X } from 'lucide-react'
import { createContext, useCallback, useContext, useLayoutEffect, useRef, useState, type ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import { Button } from './Button'
import css from './Dialog.module.css'

const useTexts = defineTexts({ cancel: 'Отмена', close: 'Закрыть' }, { cancel: 'Cancel', close: 'Close' })

interface DialogProps {
  title: ReactNode
  onClose: () => void
  children?: ReactNode
  actions?: ReactNode
}

/** Окно поверх страницы, на телефоне выезжает снизу. */
export function Dialog({ title, onClose, children, actions }: DialogProps) {
  const t = useTexts()
  const dialog = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const opened = dialog.current!
    opened.showModal()
    return () => opened.close() // закрытое окно возвращает фокус на кнопку, с которой его открыли, а просто убранное нет
  }, [])

  return (
    <dialog
      ref={dialog}
      className={css.dialog}
      onClose={() => !dialog.current?.open && onClose()} // при разработке React убирает и ставит окно дважды, и это событие приходит уже к открытому
      onClick={(event) => event.target === dialog.current && dialog.current.close()}
    >
      <div className={css.body}>
        <header>
          <h2>{title}</h2>
          <Button look="quiet" size="small" icon={X} aria-label={t.close} onClick={() => dialog.current?.close()} />
        </header>
        {children && <div className={css.content}>{children}</div>}
        {actions && <footer>{actions}</footer>}
      </div>
    </dialog>
  )
}

interface Question {
  title: string
  text?: ReactNode
  confirm: string // что написано на кнопке: «Удалить», а не «Да»
  isDanger?: boolean
}

type Ask = (question: Question) => Promise<boolean>
const ConfirmContext = createContext<Ask | null>(null)

/** Переспрашивает перед тем, что не вернуть: if (await confirm({...})) … */
export function ConfirmProvider({ children }: { children: ReactNode }) {
  const t = useTexts()
  const [question, setQuestion] = useState<(Question & { answer: (isSure: boolean) => void }) | null>(null)
  const ask = useCallback<Ask>((next) => new Promise((resolve) => setQuestion({ ...next, answer: resolve })), [])
  const answer = (isSure: boolean) => {
    question?.answer(isSure)
    setQuestion(null)
  }

  return (
    <ConfirmContext value={ask}>
      {children}
      {question && (
        <Dialog
          title={question.title}
          onClose={() => answer(false)}
          actions={
            <>
              <Button onClick={() => answer(false)}>{t.cancel}</Button>
              <Button look={question.isDanger ? 'danger' : 'main'} onClick={() => answer(true)}>
                {question.confirm}
              </Button>
            </>
          }
        >
          {question.text}
        </Dialog>
      )}
    </ConfirmContext>
  )
}

export function useConfirm(): Ask {
  const ask = useContext(ConfirmContext)
  if (!ask) throw new Error('ConfirmProvider не найден')
  return ask
}
