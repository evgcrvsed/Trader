import { HandCoins, ShoppingCart, Tag } from 'lucide-react'

import { defineTexts } from '@/i18n'
import { Card, LinkButton } from '@/ui'

import css from './HowItWorks.module.css'

const ICONS = [ShoppingCart, HandCoins, Tag]

const useTexts = defineTexts(
  {
    title: 'Как это работает',
    queue: 'Посмотреть, что встанет',
    steps: [
      { title: 'Бот ставит заявку', text: 'Например: куплю за 5 ₽ то, что обычно берут за 9 ₽. Деньги пока остаются на балансе' },
      { title: 'Кто-то спешит продать', text: 'И отдаёт предмет по твоей цене. Тогда Steam списывает деньги, а предмет приходит тебе' },
      { title: 'Бот продаёт купленное', text: 'По обычной цене. Разница за вычетом комиссии Steam остаётся тебе' },
    ],
  },
  {
    title: 'How it works',
    queue: 'See what will be placed',
    steps: [
      { title: 'The bot places an order', text: 'For example: I will pay 5 ₽ for what people usually buy for 9 ₽. The money stays on the balance for now' },
      { title: 'Somebody is in a hurry to sell', text: 'And gives the item away at your price. Then Steam takes the money, and the item comes to you' },
      { title: 'The bot sells what it bought', text: 'At the usual price. The difference minus the Steam fee is yours' },
    ],
  },
)

/** Для того, кто видит закупку впервые. hasPlan — уже есть что показать в очереди. */
export function HowItWorks({ hasPlan }: { hasPlan: boolean }) {
  const t = useTexts()
  return (
    <Card title={t.title} actions={hasPlan && <LinkButton to="/buying/waiting">{t.queue}</LinkButton>}>
      <ol className={css.steps}>
        {t.steps.map(({ title, text }, index) => {
          const Icon = ICONS[index]!
          return (
            <li key={title}>
              <span className={css.icon}>
                <Icon size={20} />
              </span>
              <h3>{title}</h3>
              <p>{text}</p>
            </li>
          )
        })}
      </ol>
    </Card>
  )
}
