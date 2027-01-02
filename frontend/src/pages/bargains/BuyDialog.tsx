import { useQueryClient } from '@tanstack/react-query'
import { Check, LoaderCircle, WalletCards, X } from 'lucide-react'
import { useRef, useState } from 'react'

import { request } from '@/api/client'
import { useStatus } from '@/api/queries'
import type { GameToBuy } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, Dialog, LinkButton, Note, useErrorText } from '@/ui'

import { Agreement } from './Agreement'
import css from './BuyDialog.module.css'

const useTexts = defineTexts(
  {
    askOne: (name: string) => `Купить ${name}?`,
    askMany: (count: number) => `Купить ${ru.count(count, 'игру', 'игры', 'игр')}?`,
    charge: (price: string) => `С баланса Steam спишется ${price}`,
    left: (left: string) => `, останется ${left}`,
    poor: (balance: string, missing: string) => `На балансе ${balance}, не хватает ${missing}. Пополни его в Steam и попробуй снова`,
    refund: 'Вернуть деньги потом нельзя: чтобы выбить карточки, бот проводит в игре больше двух часов',
    cancel: 'Отмена',
    buy: (price: string) => `Купить за ${price}`,
    buying: 'Покупаю',
    boughtOne: 'Игра куплена',
    boughtMany: (count: number, total: number) => `Куплено игр: ${count} из ${total}`,
    failed: 'Купить не вышло',
    next: 'Скоро бот начнёт выбивать карточки, первые обычно выпадают часа через три',
    seeBought: 'Что куплено',
    close: 'Закрыть',
  },
  {
    askOne: (name: string) => `Buy ${name}?`,
    askMany: (count: number) => `Buy ${en.count(count, 'game', 'games')}?`,
    charge: (price: string) => `${price} will be taken from your Steam balance`,
    left: (left: string) => `, ${left} will remain`,
    poor: (balance: string, missing: string) => `The balance is ${balance}, ${missing} short. Top it up on Steam and try again`,
    refund: 'There are no refunds afterwards: to farm the cards, the bot spends more than two hours in the game',
    cancel: 'Cancel',
    buy: (price: string) => `Buy for ${price}`,
    buying: 'Buying',
    boughtOne: 'The game is yours',
    boughtMany: (count: number, total: number) => `Games bought: ${count} of ${total}`,
    failed: 'Could not buy it',
    next: 'The bot will start farming the cards soon, the first ones usually drop in about three hours',
    seeBought: 'What was bought',
    close: 'Close',
  },
)

const BOUGHT = ''

/** Покупает игры с баланса Steam: сначала переспрашивает, потом берёт их по одной. */
export function BuyDialog({ games, onClose }: { games: GameToBuy[]; onClose: () => void }) {
  const t = useTexts()
  const format = useFormat()
  const client = useQueryClient()
  const getErrorText = useErrorText()
  const balance = useStatus().data?.account?.balance ?? null
  const [outcomes, setOutcomes] = useState<Record<string, string>>({}) // чем кончилась каждая покупка: BOUGHT или почему не вышло
  const [buying, setBuying] = useState<string | null>(null)
  const isClosed = useRef(false)

  const total = games.reduce((sum, game) => sum + game.price, 0)
  const isDone = Object.keys(outcomes).length === games.length
  const isAsking = !isDone && buying === null
  const isPoor = balance !== null && balance < total
  const bought = Object.values(outcomes).filter((outcome) => outcome === BOUGHT).length
  const [only] = games.length === 1 ? games : []

  const buy = async () => {
    for (const game of games) {
      if (isClosed.current) break // окно закрыли: остальное не покупаем
      setBuying(game.id)
      let outcome = BOUGHT
      try {
        await request('POST', '/bargains/buy', { id: game.id, price: game.price })
      } catch (error) {
        outcome = getErrorText(error as Error)
      }
      setOutcomes((known) => ({ ...known, [game.id]: outcome }))
    }
    setBuying(null)
    for (const key of ['bargains', 'cards', 'home', 'status']) client.invalidateQueries({ queryKey: [key] })
  }

  const title = isAsking
    ? only
      ? t.askOne(only.name)
      : t.askMany(games.length)
    : buying !== null
      ? t.buying
      : !only
        ? t.boughtMany(bought, games.length)
        : bought
          ? t.boughtOne
          : t.failed
  return (
    <Dialog
      title={title}
      onClose={() => {
        isClosed.current = true
        onClose()
      }}
      actions={
        isDone ? (
          <>
            {bought > 0 && (
              <LinkButton to="/bargains/bought" icon={WalletCards} onClick={onClose}>
                {t.seeBought}
              </LinkButton>
            )}
            <Button look="main" onClick={onClose}>
              {t.close}
            </Button>
          </>
        ) : (
          <>
            {isAsking && <Button onClick={onClose}>{t.cancel}</Button>}
            <Button look="main" isBusy={!isAsking} disabled={isPoor} onClick={buy}>
              {t.buy(format.money(total))}
            </Button>
          </>
        )
      }
    >
      <div className={css.content}>
        {(!only || outcomes[only.id]) && (
          <ul className={css.games}>
            {games.map((game) => (
              <li key={game.id}>
                <div>
                  {game.name}
                  {outcomes[game.id] && <p>{outcomes[game.id]}</p>}
                </div>
                <strong>{format.money(game.price)}</strong>
                {!isAsking && <Mark outcome={outcomes[game.id]} isBuying={buying === game.id} />}
              </li>
            ))}
          </ul>
        )}
        {isDone ? (
          bought > 0 && <p>{t.next}</p>
        ) : isPoor && isAsking ? (
          <Note tone="warn">{t.poor(format.money(balance), format.money(total - balance))}</Note>
        ) : (
          <>
            <p>
              {t.charge(format.money(total))}
              {isAsking && balance !== null && t.left(format.money(balance - total))}
            </p>
            <p>{t.refund}</p>
            <Agreement />
          </>
        )}
      </div>
    </Dialog>
  )
}

function Mark({ outcome, isBuying }: { outcome: string | undefined; isBuying: boolean }) {
  if (isBuying) return <LoaderCircle className={css.spinner} size={18} />
  if (outcome === undefined) return <span className={css.mark} />
  return outcome === BOUGHT ? <Check className={css.good} size={18} /> : <X className={css.bad} size={18} />
}
