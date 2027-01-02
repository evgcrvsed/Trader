import { ExternalLink, Settings, ShieldCheck } from 'lucide-react'

import { useSettings } from '@/api/queries'
import type { Demand, Lot } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { DemandBadge, Dialog, ItemImage, LinkButton, Note } from '@/ui'

import css from './LotDialog.module.css'
import { describe } from './lots'
import { LotSums } from './LotSums'

const useTexts = defineTexts(
  {
    listed: (time: string) => `Выставлено ${time}`,
    market: 'Открыть на маркете',
    waiting: 'Лот ещё не подтверждён в Steam Guard, поэтому на маркете его не видно. Обычно бот подтверждает сам',
    confirm: 'Открыть подтверждения',
    unwatched: 'За этим лотом бот не следит: этой игры нет в настройках продажи',
    settings: 'К настройкам продажи',
    demand: 'Спрос',
    speed: { hot: 'Должны купить скоро.', warm: 'Покупатель найдётся не сразу.', cold: 'Может стоять долго.' } as Record<Demand, string>,
    offers: (best: string, share: string, count: number) =>
      `Сейчас за такой предмет дают до ${best}, это ${share} от твоей цены. Всего ${ru.count(count, 'заявка', 'заявки', 'заявок')} на покупку.`,
    noOffers: 'Заявок на покупку сейчас нет.',
    unknown: 'Заявки на такой предмет бот ещё не смотрел.',
    details: 'Описание',
  },
  {
    listed: (time: string) => `Listed ${time}`,
    market: 'Open on the market',
    waiting: 'The listing is not confirmed in Steam Guard yet, so nobody sees it on the market. Usually the bot confirms it itself',
    confirm: 'Open confirmations',
    unwatched: 'The bot does not watch this listing: its game is not in the selling settings',
    settings: 'To the selling settings',
    demand: 'Demand',
    speed: { hot: 'It should sell soon.', warm: 'It will take a while to sell.', cold: 'It may stay on sale for a long time.' } as Record<Demand, string>,
    offers: (best: string, share: string, count: number) =>
      `The best offer for such an item is ${best} now, ${share} of your price. ${en.count(count, 'buy order', 'buy orders')} in all.`,
    noOffers: 'There are no buy orders now.',
    unknown: 'The bot has not looked at the buy orders for this item yet.',
    details: 'Description',
  },
)

/** Всё об одном лоте: сколько придёт, почему такой спрос и что это за предмет. */
export function LotDialog({ lot, onClose }: { lot: Lot; onClose: () => void }) {
  const t = useTexts()
  const format = useFormat()
  const { item } = lot
  return (
    <Dialog title={item.title} onClose={onClose}>
      <div className={css.lot}>
        <div className={css.head}>
          <ItemImage icon={item.icon} size={92} />
          <div>
            <p>{describe(item)}</p>
            <p>{t.listed(format.moment(lot.listed_at))}</p>
            <LinkButton to={item.url} target="_blank" rel="noreferrer" size="small" icon={ExternalLink}>
              {t.market}
            </LinkButton>
          </div>
        </div>
        <LotNotes lot={lot} />
        <LotSums lot={lot} />
        <section>
          <h3>
            {t.demand} <DemandBadge demand={lot.demand} />
          </h3>
          <p>
            {lot.demand ? t.speed[lot.demand] : t.unknown}{' '}
            {lot.best_order === 0 && t.noOffers}
            {lot.best_order ? t.offers(format.money(lot.best_order), format.percent((lot.best_order / lot.price) * 100), lot.orders_count ?? 0) : null}
          </p>
        </section>
        {lot.details && (
          <section>
            <h3>{t.details}</h3>
            <p>{lot.details}</p>
          </section>
        )}
      </div>
    </Dialog>
  )
}

/** Что с лотом не так. Игру, которой нет в настройках, ведёт сам владелец: цену такого лота бот не меняет. */
function LotNotes({ lot }: { lot: Lot }) {
  const t = useTexts()
  const settings = useSettings().data
  const isWatched = !settings || settings.selling.games.includes(lot.item.app_id)
  const canWatch = settings?.games.some((game) => game.app_id === lot.item.app_id)
  return (
    <>
      {lot.waiting > 0 && (
        <Note tone="warn" action={<LinkButton to="/settings/confirmations" size="small" icon={ShieldCheck}>{t.confirm}</LinkButton>}>
          {t.waiting}
        </Note>
      )}
      {!isWatched && (
        <Note action={canWatch && <LinkButton to="/selling/settings" size="small" icon={Settings}>{t.settings}</LinkButton>}>{t.unwatched}</Note>
      )}
    </>
  )
}
