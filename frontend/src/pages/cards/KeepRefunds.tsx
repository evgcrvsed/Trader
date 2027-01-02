import { useSaveSettings } from '@/api/queries'
import type { CardGame, CardsSettings } from '@/api/types'
import { defineTexts } from '@/i18n'
import { Card, Switch, useConfirm, useToast } from '@/ui'

const useTexts = defineTexts(
  {
    label: 'Не трогать игры, за которые ещё можно вернуть деньги',
    hint: 'Steam возвращает деньги, если игра куплена меньше 14 дней назад и в ней меньше двух часов, а бот эти часы наберёт. Отдельную игру можно разрешить в списке',
    title: 'Выбивать и в недавно купленных играх?',
    text: (games: string) => `Бот возьмётся и за ${games}. Когда наберётся два часа, вернуть деньги уже не получится.`,
    farm: 'Выбивать',
  },
  {
    label: 'Leave alone the games that can still be refunded',
    hint: 'Steam refunds a game bought less than 14 days ago with less than two hours played, and the bot would go over those hours. You can allow a single game in the list',
    title: 'Farm recently bought games too?',
    text: (games: string) => `The bot will take up ${games} as well. After two hours of playtime there is no refund any more.`,
    farm: 'Farm them',
  },
)

/** Беречь ли право вернуть деньги за недавнюю покупку. Действует сразу. */
export function KeepRefunds({ settings, games }: { settings: CardsSettings; games: CardGame[] }) {
  const t = useTexts()
  const confirm = useConfirm()
  const toast = useToast()
  const save = useSaveSettings('cards')
  const kept = games.filter((game) => game.state === 'refund').map((game) => game.name)

  const change = async (isKept: boolean) => {
    if (!isKept && kept.length && !(await confirm({ title: t.title, text: t.text(kept.join(', ')), confirm: t.farm }))) return
    save.mutate({ keep_refunds: isKept }, { onError: toast.showError })
  }

  return (
    <Card>
      <Switch
        label={t.label}
        hint={t.hint}
        isOn={save.isPending ? save.variables.keep_refunds : settings.keep_refunds}
        disabled={save.isPending}
        onChange={change}
      />
    </Card>
  )
}
