import { Hourglass, PackageSearch, ShoppingCart } from 'lucide-react'

import { useParsedGames, useSettings, useStatus } from '@/api/queries'
import type { Orders } from '@/api/types'
import { defineTexts } from '@/i18n'
import { Empty, LinkButton } from '@/ui'

import { HowItWorks } from './HowItWorks'

const useTexts = defineTexts(
  {
    nothing: 'Заявок пока нет',
    stopped: 'Они появятся, когда запустишь бота',
    soon: 'Бот ставит их понемногу, сначала самые выгодные',
    queue: 'Посмотреть, что встанет',
    full: 'Очередь пуста',
    fullText: 'Сначала боту нужно что-нибудь продать, потом он поставит новые заявки',
    all: 'Всё подходящее уже стоит',
    allText: 'Найдётся новое, и бот поставит его сам',
    unknown: 'Бот ещё не знает, что выгодно купить',
    left: (games: string) => `Цены собраны не везде, осталось: ${games}. Найдётся выгодное, и бот поставит его сам`,
    toParser: 'Открыть парсер цен',
    unsuitable: 'Пока ничего не подходит',
    unsuitableText: 'В выбранных играх нет предметов с таким заработком. Можно добавить игру или смягчить условия',
    toSettings: 'Открыть настройки',
  },
  {
    nothing: 'No orders yet',
    stopped: 'They will appear when you start the bot',
    soon: 'The bot places them little by little, the most profitable first',
    queue: 'See what will be placed',
    full: 'The queue is empty',
    fullText: 'The bot has to sell something first, then it will place new orders',
    all: 'Everything suitable is already standing',
    allText: 'When something new is found, the bot will place it itself',
    unknown: 'The bot does not know yet what is worth buying',
    left: (games: string) => `Not all prices are collected, still to do: ${games}. When a good deal is found, the bot will place it itself`,
    toParser: 'Open the price scanner',
    unsuitable: 'Nothing fits yet',
    unsuitableText: 'There are no items with such a profit in the chosen games. You can add a game or loosen the conditions',
    toSettings: 'Open the settings',
  },
)

/** Почему список пуст и что с этим сделать. isStanding — смотрим стоящие заявки, а не очередь. */
export function NoOrders({ orders, isStanding }: { orders: Orders; isStanding: boolean }) {
  const t = useTexts()
  const settings = useSettings().data
  const status = useStatus().data
  const games = useParsedGames().data
  if (!settings || !status || !games) return null

  if (isStanding && !settings.switches.buying) return <HowItWorks hasPlan={orders.waiting > 0} />
  if (isStanding && orders.waiting > 0) {
    return (
      <Empty icon={ShoppingCart} title={t.nothing} action={<LinkButton to="/buying/waiting">{t.queue}</LinkButton>}>
        {status.is_on ? t.soon : t.stopped}
      </Empty>
    )
  }
  if (orders.unsold >= settings.buying.max_unsold) {
    return (
      <Empty icon={Hourglass} title={t.full}>
        {t.fullText}
      </Empty>
    )
  }

  const isCollected = (appId: string) => games.some((game) => game.app_id === appId && game.parsed_at)
  const left = settings.games.filter((game) => settings.buying.games.includes(game.app_id) && !isCollected(game.app_id)).map((game) => game.title)
  if (left.length > 0) {
    return (
      <Empty icon={PackageSearch} title={orders.standing > 0 ? t.all : t.unknown} action={<LinkButton to="/finds">{t.toParser}</LinkButton>}>
        {t.left(left.join(', '))}
      </Empty>
    )
  }
  if (orders.standing > 0) {
    return (
      <Empty icon={ShoppingCart} title={t.all}>
        {t.allText}
      </Empty>
    )
  }
  return (
    <Empty icon={ShoppingCart} title={t.unsuitable} action={<LinkButton to="/buying/settings">{t.toSettings}</LinkButton>}>
      {t.unsuitableText}
    </Empty>
  )
}
