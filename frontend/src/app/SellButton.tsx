import { Tag } from 'lucide-react'

import { useSaveSettings, useSettings, useSwitch } from '@/api/queries'
import { defineTexts } from '@/i18n'
import { Button, useToast } from '@/ui'

import { useSellingQuestion } from './useSellingQuestion'

const useTexts = defineTexts(
  { turnOn: 'Включить продажу', on: 'Продажа включена', title: 'Продавать и это?', sell: 'Продавать', added: 'Готово, бот будет это продавать' },
  { turnOn: 'Turn selling on', on: 'Selling is on', title: 'Sell this too?', sell: 'Sell it', added: 'Done, the bot will sell it' },
)

/** Кнопка рядом с тем, что бот не продаёт. Включает продажу, а если она уже включена, добавляет в неё эти игры. */
export function SellButton({ games = [] }: { games?: string[] }) {
  const t = useTexts()
  const toast = useToast()
  const ask = useSellingQuestion()
  const settings = useSettings().data
  const save = useSaveSettings('selling')
  const change = useSwitch()
  if (!settings) return null

  const { selling, switches } = settings
  const sell = async () => {
    if (!(await ask(switches.selling ? { title: t.title, confirm: t.sell, games } : undefined))) return
    try {
      if (switches.selling) await save.mutateAsync({ ...selling, games: [...selling.games, ...games] })
      else await change.mutateAsync({ name: 'selling', isOn: true })
      toast.show(switches.selling ? t.added : t.on)
    } catch (error) {
      toast.showError(error as Error)
    }
  }
  return (
    <Button size="small" icon={Tag} isBusy={save.isPending || change.isPending} onClick={sell}>
      {switches.selling ? t.sell : t.turnOn}
    </Button>
  )
}
