import { SearchX, X } from 'lucide-react'

import { defineTexts } from '@/i18n'

import { Button } from './Button'
import { Empty } from './Empty'

const useTexts = defineTexts(
  { title: 'Ничего не нашлось', hint: 'Попробуй другое слово или убери фильтры', reset: 'Показать все' },
  { title: 'Nothing found', hint: 'Try another word or remove the filters', reset: 'Show all' },
)

/** Предметы есть, но поиск и фильтры скрыли все. */
export function NothingFound({ onReset }: { onReset: () => void }) {
  const t = useTexts()
  return (
    <Empty
      icon={SearchX}
      title={t.title}
      action={
        <Button icon={X} onClick={onReset}>
          {t.reset}
        </Button>
      }
    >
      {t.hint}
    </Empty>
  )
}
