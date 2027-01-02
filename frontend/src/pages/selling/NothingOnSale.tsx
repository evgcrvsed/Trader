import { Backpack, Gamepad2, Tag } from 'lucide-react'

import { useLive, useSettings, useSkipped, useStatus } from '@/api/queries'
import { defineTexts, en, ru } from '@/i18n'
import { Empty, LinkButton, Skeleton } from '@/ui'

const useTexts = defineTexts(
  {
    offTitle: 'На продаже ничего нет: продажа выключена',
    off: 'Включи её, и бот сам выставит из инвентаря всё, что можно продать',
    stoppedTitle: 'На продаже ничего нет: бот остановлен',
    stopped: 'Запусти его, и он сам выставит из инвентаря всё, что можно продать',
    noGamesTitle: 'Не выбрано, что продавать',
    noGames: 'Отметь игры, предметы из которых бот может выставлять',
    chooseGames: 'Выбрать игры',
    firstTitle: 'Бот разбирает инвентарь',
    first: 'Он узнаёт цену каждого предмета, на это нужно несколько минут. Всё, что он выставит, сразу появится тут',
    nothingTitle: 'Продавать пока нечего',
    nothing: (minutes: number) => `Новые предметы в инвентаре бот ищет раз в ${ru.count(minutes, 'минуту', 'минуты', 'минут')} и выставляет сам`,
    skipped: (count: number) =>
      `. Ещё ${ru.count(count, 'предмет стоит', 'предмета стоят', 'предметов стоят')} слишком дёшево, ${count === 1 ? 'его' : 'их'} он пока не выставляет`,
    showSkipped: 'Посмотреть эти предметы',
  },
  {
    offTitle: 'Nothing is on sale: selling is off',
    off: 'Turn it on and the bot will list everything from your inventory that can be sold',
    stoppedTitle: 'Nothing is on sale: the bot is stopped',
    stopped: 'Start it and it will list everything from your inventory that can be sold',
    noGamesTitle: 'Nothing is chosen for sale',
    noGames: 'Tick the games whose items the bot may list',
    chooseGames: 'Choose games',
    firstTitle: 'The bot is going through your inventory',
    first: 'It looks up the price of every item, this takes a few minutes. Whatever it lists appears here at once',
    nothingTitle: 'Nothing to sell yet',
    nothing: (minutes: number) => `The bot looks for new items in your inventory every ${en.count(minutes, 'minute', 'minutes')} and lists them on its own`,
    skipped: (count: number) => `. ${en.count(count, 'more item is', 'more items are')} too cheap, it does not list ${count === 1 ? 'it' : 'them'} yet`,
    showSkipped: 'See these items',
  },
)

/** Почему на продаже пусто. Включить продажу и запустить бота предлагает рамка страницы, тут эти кнопки не повторяем. */
export function NothingOnSale() {
  const t = useTexts()
  const status = useStatus().data
  const settings = useSettings().data
  const live = useLive().data
  const skipped = useSkipped().data
  if (!status || !settings || !live || !skipped) return <Skeleton />

  if (!settings.switches.selling) return <Empty icon={Tag} title={t.offTitle}>{t.off}</Empty>
  if (!status.is_on) return <Empty icon={Tag} title={t.stoppedTitle}>{t.stopped}</Empty>
  if (!settings.selling.games.length) {
    return (
      <Empty icon={Gamepad2} title={t.noGamesTitle} action={<LinkButton to="/selling/settings" icon={Gamepad2}>{t.chooseGames}</LinkButton>}>
        {t.noGames}
      </Empty>
    )
  }
  // Время следующего круга известно только после первого
  if (!live.next_round) return <Empty icon={Backpack} title={t.firstTitle}>{t.first}</Empty>
  return (
    <Empty icon={Tag} title={t.nothingTitle} action={skipped.length > 0 && <LinkButton to="/selling/skipped">{t.showSkipped}</LinkButton>}>
      {t.nothing(settings.general.inventory_lifetime)}
      {skipped.length > 0 && t.skipped(skipped.length)}
    </Empty>
  )
}
