import { Play } from 'lucide-react'

import { useSettings, useStatus, useTradingSwitch } from '@/api/queries'
import { defineTexts } from '@/i18n'
import { Button } from '@/ui'

import { useStartQuestion } from './useSellingQuestion'

const useTexts = defineTexts({ start: 'Запустить бота' }, { start: 'Start the bot' })

/** Запускает остановленного бота. Одна на весь кабинет, чтобы перед первым запуском спрашивала на любой странице. */
export function StartButton({ size }: { size?: 'small' }) {
  const t = useTexts()
  const ask = useStartQuestion()
  const trading = useTradingSwitch()
  const account = useStatus().data?.account
  const settings = useSettings().data // пока их нет, не знаем, о чём спрашивать
  if (!account) return null
  return (
    <Button
      look="main"
      size={size}
      icon={Play}
      disabled={!settings}
      isBusy={trading.isPending}
      onClick={async () => (await ask()) && trading.mutate({ account: account.id, isOn: true })}
    >
      {t.start}
    </Button>
  )
}
