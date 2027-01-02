import { useQueryClient } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'

import { request } from '@/api/client'
import { useAction, useSettings } from '@/api/queries'
import type { ParsedGame } from '@/api/types'
import { defineTexts, en, ru } from '@/i18n'
import { Button, useConfirm, useToast } from '@/ui'

import { useScanTime } from './useScanTime'

const useTexts = defineTexts(
  {
    restart: 'Собрать заново',
    title: (game: string) => `Собрать ${game} заново?`,
    text: (count: number, speed: number, time: string) =>
      `Бот заново проверит ${ru.count(count, 'предмет', 'предмета', 'предметов')}. В минуту выходит около ${speed}, так что это займёт не меньше ${time}.\n\nСтарые цены останутся, пока не появятся новые.`,
    off: 'Парсер сейчас выключен, поэтому начнёт, когда ты его включишь.',
    done: (game: string) => `${game} снова в очереди на сбор`,
  },
  {
    restart: 'Collect again',
    title: (game: string) => `Collect ${game} again?`,
    text: (count: number, speed: number, time: string) =>
      `The bot will check ${en.count(count, 'item', 'items')} again. It does about ${speed} a minute, so it takes at least ${time}.\n\nThe old prices stay until the new ones come.`,
    off: 'The scanner is off now, so it will start when you turn it on.',
    done: (game: string) => `${game} is back in the queue`,
  },
)

/** Узнать цены собранной игры заново. Это часы работы, поэтому сначала спрашивает. */
export function RestartButton({ game }: { game: ParsedGame }) {
  const t = useTexts()
  const toast = useToast()
  const confirm = useConfirm()
  const client = useQueryClient()
  const { speed, getTime } = useScanTime()
  const isOn = useSettings().data?.switches.parser
  const restart = useAction(() => request('POST', `/games/${game.app_id}/restart`), {
    onSuccess: () => {
      toast.show(t.done(game.title))
      return Promise.all([['games'], ['finds'], ['home']].map((queryKey) => client.invalidateQueries({ queryKey })))
    },
  })

  const ask = async () => {
    const text = t.text(game.total, speed, getTime(game.total))
    if (await confirm({ title: t.title(game.title), text: isOn ? text : `${text}\n\n${t.off}`, confirm: t.restart })) restart.mutate()
  }

  return (
    <Button size="small" icon={RefreshCw} isBusy={restart.isPending} onClick={ask}>
      {t.restart}
    </Button>
  )
}
