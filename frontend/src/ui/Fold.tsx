import { ChevronDown } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import css from './Fold.module.css'

interface FoldProps {
  name: string // под этим именем браузер помнит, свёрнуто или нет
  title: ReactNode
  isOpenAtFirst?: boolean
  children: ReactNode
}

/** Часть блока, которую можно свернуть. Выбор запоминается. */
export function Fold({ name, title, isOpenAtFirst = false, children }: FoldProps) {
  const key = `fold-${name}`
  const [isOpen, setIsOpen] = useState(() => (localStorage.getItem(key) ?? String(isOpenAtFirst)) === 'true')
  return (
    <details
      className={css.fold}
      open={isOpen}
      onToggle={(event) => {
        setIsOpen(event.currentTarget.open)
        localStorage.setItem(key, String(event.currentTarget.open))
      }}
    >
      <summary>
        {title}
        <ChevronDown size={18} />
      </summary>
      <div>{children}</div>
    </details>
  )
}
