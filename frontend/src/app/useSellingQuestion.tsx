import { Gamepad2 } from 'lucide-react'
import { useNavigate } from 'react-router'

import { useHome, useSettings } from '@/api/queries'
import { defineTexts } from '@/i18n'
import { Button, useConfirm } from '@/ui'

import { STEAM } from './engines'

const useTexts = defineTexts(
  {
    title: 'Включить продажу?',
    text: (games: string) =>
      `Бот выставит на маркет всё, что можно продать, из твоего инвентаря: ${games}.\n\nПроданное не вернуть. Если предметы какой-то игры хочешь оставить себе, сначала выбери, что продавать.`,
    steam: 'Steam (карточки, фоны, смайлы)',
    choose: 'Выбрать игры',
    turnOn: 'Включить продажу',
    startTitle: 'Запустить бота?',
    start: 'Запустить',
  },
  {
    title: 'Turn selling on?',
    text: (games: string) =>
      `The bot will list everything that can be sold from your inventory: ${games}.\n\nWhat is sold cannot be taken back. If you want to keep the items of some game, choose what to sell first.`,
    steam: 'Steam (cards, backgrounds, emoticons)',
    choose: 'Choose games',
    turnOn: 'Turn selling on',
    startTitle: 'Start the bot?',
    start: 'Start',
  },
)

interface Occasion {
  title?: string
  confirm?: string // что написано на кнопке
  games?: string[] // что начнёт продаваться, обычно это все отмеченные игры
}

/** Проданное не вернуть, поэтому, прежде чем бот начнёт продавать, говорим, что именно он выставит, и даём выбрать другое. */
export function useSellingQuestion() {
  const t = useTexts()
  const confirm = useConfirm()
  const navigate = useNavigate()
  const settings = useSettings().data

  return async ({ title = t.title, confirm: yes = t.turnOn, games = settings?.selling.games ?? [] }: Occasion = {}) => {
    const titles = settings?.games.filter((game) => games.includes(game.app_id)).map((game) => (game.app_id === STEAM ? t.steam : game.title)) ?? []
    if (!titles.length) return true // ни одной игры не отмечено, выставлять нечего
    const choose = (event: React.MouseEvent) => {
      event.currentTarget.closest('dialog')?.close()
      navigate('/selling/settings')
    }
    const text = (
      <>
        {t.text(titles.join(', '))}
        {'\n\n'}
        <Button size="small" icon={Gamepad2} onClick={choose}>
          {t.choose}
        </Button>
      </>
    )
    return confirm({ title, text, confirm: yes })
  }
}

/** Самый первый запуск сразу отправит на маркет весь инвентарь, о нём спрашиваем. Дальше бот только продолжает начатое. */
export function useStartQuestion() {
  const t = useTexts()
  const ask = useSellingQuestion()
  const isSelling = useSettings().data?.switches.selling
  const home = useHome().data
  const isFirst = !home?.selling.lots && !home?.events.length // ни своих лотов, ни сделок бот ещё не видел
  return async () => !isSelling || !isFirst || ask({ title: t.startTitle, confirm: t.start })
}
