import { Play, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { useStatus, useTradingSwitch } from '@/api/queries'
import { defineTexts } from '@/i18n'
import { Button, Empty } from '@/ui'

const useTexts = defineTexts({ start: 'Запустить бота' }, { start: 'Start the bot' })

interface NothingYetProps {
  icon: LucideIcon
  title: string
  children: ReactNode // что тут появится, когда бот поработает
}

/** Пусто, потому что бот ещё не работал. Если он стоит, тут же можно запустить. */
export function NothingYet({ icon, title, children }: NothingYetProps) {
  const t = useTexts()
  const status = useStatus().data
  const trading = useTradingSwitch()
  return (
    <Empty
      icon={icon}
      title={title}
      action={
        status?.account &&
        !status.is_on && (
          <Button look="main" icon={Play} isBusy={trading.isPending} onClick={() => trading.mutate({ account: status.account!.id, isOn: true })}>
            {t.start}
          </Button>
        )
      }
    >
      {children}
    </Empty>
  )
}
