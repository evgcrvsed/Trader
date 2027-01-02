import { Hammer, ScanSearch, ShoppingCart, SlidersHorizontal, Tag, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import type { Couriers } from '@/api/types'
import { defineTexts, useFormat } from '@/i18n'
import { Fold } from '@/pages/cards/Fold'
import { Card, LinkButton } from '@/ui'

import { BuyingSwitch } from './BuyingSwitch'
import css from './HowItWorks.module.css'

const useTexts = defineTexts(
  {
    title: 'Как это работает',
    find: 'Бот находит курьера',
    findText: 'Такого, у которого гем внутри дороже его самого',
    youBuy: 'Ты покупаешь его',
    youBuyText: 'По ссылке из списка ниже. Или разреши это боту',
    botBuys: 'Бот покупает его',
    botBuysText: 'Сам, как только найдёт, но в пределах, которые ты задашь',
    takeOut: 'Ты вынимаешь гем',
    takeOutText: 'Прямо в Dota 2, курьер при этом пропадает. Нужен молот',
    hammerPrice: (price: string) => `, сейчас он стоит ${price}`,
    sell: 'Бот продаёт гем',
    sellText: 'Сам выставит его на маркет, когда увидит в инвентаре',
    limits: 'Изменить пределы',
  },
  {
    title: 'How it works',
    find: 'The bot finds a courier',
    findText: 'One whose gem costs more than the courier itself',
    youBuy: 'You buy it',
    youBuyText: 'Through the link in the list below. Or let the bot do it',
    botBuys: 'The bot buys it',
    botBuysText: 'By itself, as soon as it finds one, but within the limits you set',
    takeOut: 'You take the gem out',
    takeOutText: 'Right in Dota 2, the courier disappears. You need the',
    hammerPrice: (price: string) => `, now ${price}`,
    sell: 'The bot sells the gem',
    sellText: 'It lists the gem on the market once it sees it in the inventory',
    limits: 'Change the limits',
  },
)

/** Весь путь от курьера до денег и кто что делает. */
export function HowItWorks({ hammer, isBuying }: { hammer: Couriers['hammer']; isBuying: boolean }) {
  const t = useTexts()
  const format = useFormat()
  return (
    <Card>
      <Fold name="couriers" title={t.title} isOpenAtFirst>
        <ol className={css.steps}>
          <Step icon={ScanSearch} title={t.find}>
            {t.findText}
          </Step>
          <Step icon={ShoppingCart} title={isBuying ? t.botBuys : t.youBuy}>
            {isBuying ? t.botBuysText : t.youBuyText}
          </Step>
          <Step icon={Hammer} title={t.takeOut}>
            {t.takeOutText}{' '}
            <a href={hammer.url} target="_blank" rel="noreferrer">
              {hammer.name}
            </a>
            {hammer.price > 0 && t.hammerPrice(format.money(hammer.price))}
          </Step>
          <Step icon={Tag} title={t.sell}>
            {t.sellText}
          </Step>
        </ol>
      </Fold>
      <div className={css.buying}>
        <BuyingSwitch />
        <LinkButton to="/couriers/settings" size="small" icon={SlidersHorizontal}>
          {t.limits}
        </LinkButton>
      </div>
    </Card>
  )
}

function Step({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children: ReactNode }) {
  return (
    <li>
      <span className={css.icon}>
        <Icon size={18} />
      </span>
      <div>
        <h3>{title}</h3>
        <p>{children}</p>
      </div>
    </li>
  )
}
