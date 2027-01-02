import { defineTexts } from '@/i18n'

import css from './Agreement.module.css'

const URL = 'https://store.steampowered.com/subscriber_agreement/'

const useTexts = defineTexts(
  { before: 'Покупка означает, что ты принимаешь', name: 'соглашение подписчика Steam' },
  { before: 'Buying means that you accept the', name: 'Steam Subscriber Agreement' },
)

/** На странице оплаты Steam просит принять это соглашение. Раз туда идёт бот, говорим о нём здесь. */
export function Agreement() {
  const t = useTexts()
  return (
    <p className={css.agreement}>
      {t.before}{' '}
      <a href={URL} target="_blank" rel="noreferrer">
        {t.name}
      </a>
    </p>
  )
}
