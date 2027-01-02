import { Gem, Hourglass, SearchX, SlidersHorizontal } from 'lucide-react'

import { useSettings, useStatus, useTelegram } from '@/api/queries'
import type { Couriers } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, Empty, LinkButton } from '@/ui'

const useTexts = defineTexts(
  {
    none: 'Выгодных сейчас нет',
    again: (minutes: number) => `Такие попадаются редко, и их быстро разбирают. Новых бот смотрит каждые ${ru.count(minutes, 'минуту', 'минуты', 'минут')}`,
    telegram: ' и сразу напишет в Telegram',
    idle: 'Поиск сейчас не идёт, поэтому новые не появятся',
    showAll: 'Показать всех',
    notFound: 'Среди выгодных такого нет',
    notFoundText: 'Поищи среди всех, кого проверил бот',
    searchAll: 'Искать среди всех',
    empty: 'Курьеров пока нет',
    emptyText: 'Появятся через несколько минут после того, как заработает поиск',
    collecting: 'Бот собирает курьеров',
    collectingText: 'В первый раз это занимает несколько минут',
    progress: (checked: number, total: number) => `. Видов проверено: ${ru.number(checked)} из ${ru.number(total)}`,
    tooCheap: (price: string) => `Дешевле ${price} курьеров с гемами нет`,
    tooCheapText: 'Можно поднять предел в настройках',
    toSettings: 'Изменить предел',
  },
  {
    none: 'Nothing worth buying now',
    again: (minutes: number) => `Good ones are rare and go fast. The bot looks for new ones every ${en.count(minutes, 'minute', 'minutes')}`,
    telegram: ' and writes to Telegram at once',
    idle: 'The search is not running now, so no new ones will appear',
    showAll: 'Show all',
    notFound: 'Nothing like that among the good ones',
    notFoundText: 'Search among all the couriers the bot has checked',
    searchAll: 'Search among all',
    empty: 'No couriers yet',
    emptyText: 'They will appear a few minutes after the search starts working',
    collecting: 'The bot is collecting couriers',
    collectingText: 'The first time takes a few minutes',
    progress: (checked: number, total: number) => `. Kinds checked: ${en.number(checked)} of ${en.number(total)}`,
    tooCheap: (price: string) => `There are no couriers with gems below ${price}`,
    tooCheapText: 'You can raise the limit in the settings',
    toSettings: 'Change the limit',
  },
)

/** Почему список пуст и что с этим сделать. Включить поиск и запустить бота предлагает рамка страницы. */
export function NoCouriers({ couriers, isSearch, onShowAll }: { couriers: Couriers; isSearch: boolean; onShowAll: () => void }) {
  const t = useTexts()
  const format = useFormat()
  const settings = useSettings().data
  const status = useStatus().data
  const telegram = useTelegram().data
  if (!settings || !status) return null

  const { checked, total, lots } = couriers
  const isWorking = settings.switches.couriers && status.is_on
  if (lots > 0) {
    return (
      <Empty icon={isSearch ? SearchX : Gem} title={isSearch ? t.notFound : t.none} action={<Button onClick={onShowAll}>{isSearch ? t.searchAll : t.showAll}</Button>}>
        {isSearch ? t.notFoundText : isWorking ? `${t.again(settings.couriers.every)}${telegram?.chat_id ? t.telegram : ''}` : t.idle}
      </Empty>
    )
  }
  if (total > 0 && checked === total) {
    return (
      <Empty
        icon={Gem}
        title={t.tooCheap(format.bigMoney(settings.couriers.max_price))}
        action={
          <LinkButton to="/couriers/settings" icon={SlidersHorizontal}>
            {t.toSettings}
          </LinkButton>
        }
      >
        {t.tooCheapText}
      </Empty>
    )
  }
  return (
    <Empty icon={isWorking ? Hourglass : Gem} title={isWorking ? t.collecting : t.empty}>
      {isWorking ? t.collectingText : t.emptyText}
      {isWorking && total > 0 && t.progress(checked, total)}
    </Empty>
  )
}
