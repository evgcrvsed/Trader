import { useQueryClient } from '@tanstack/react-query'
import { AppWindow, Check, ExternalLink, ShoppingCart } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { request } from '@/api/client'
import { useAction } from '@/api/queries'
import type { Cart } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Button, Dialog, LinkButton, Note, useToast } from '@/ui'

const CART = 'https://store.steampowered.com/cart/'

const useTexts = defineTexts(
  {
    title: (count: number, total: string) => `В корзине ${ru.count(count, 'игра', 'игры', 'игр')} на ${total}`,
    text: 'Осталось оплатить корзину. Это делаешь ты в Steam: сам кабинет деньги не тратит.',
    poor: (balance: string) => `На балансе ${balance}, на всё не хватит`,
    steam: 'Оплатить в Steam',
    browser: 'В браузере',
    paid: 'Я оплатил',
    bought: 'Ищу новые игры, сейчас начну выбивать карточки',
  },
  {
    title: (count: number, total: string) => `${en.count(count, 'game', 'games')} in the cart for ${total}`,
    text: 'All that is left is to pay. You do it yourself in Steam: the dashboard does not spend money.',
    poor: (balance: string) => `The balance is ${balance}, not enough for everything`,
    steam: 'Pay in Steam',
    browser: 'In the browser',
    paid: 'I have paid',
    bought: 'Looking for the new games, card farming starts soon',
  },
)

interface CartButtonProps {
  ids: string[]
  children: ReactNode
}

/** Кладёт игры в корзину Steam и ведёт туда платить. */
export function CartButton({ ids, children }: CartButtonProps) {
  const t = useTexts()
  const format = useFormat()
  const toast = useToast()
  const client = useQueryClient()
  const [cart, setCart] = useState<Cart | null>(null)
  const add = useAction(() => request<Cart>('POST', '/bargains/cart', { ids }), { onSuccess: setCart })
  const note = useAction(() => request('POST', '/bargains/bought'), {
    onSuccess: () => {
      toast.show(t.bought)
      setCart(null)
      return Promise.all([['bargains'], ['cards']].map((queryKey) => client.invalidateQueries({ queryKey })))
    },
  })
  return (
    <>
      <Button look="main" icon={ShoppingCart} isBusy={add.isPending} onClick={() => add.mutate()}>
        {children}
      </Button>
      {cart && (
        <Dialog
          title={t.title(cart.count, format.money(cart.total))}
          onClose={() => setCart(null)}
          actions={
            <>
              <Button icon={Check} isBusy={note.isPending} onClick={() => note.mutate()}>
                {t.paid}
              </Button>
              <LinkButton to={CART} target="_blank" rel="noreferrer" icon={ExternalLink}>
                {t.browser}
              </LinkButton>
              <LinkButton to={`steam://openurl/${CART}`} look="main" icon={AppWindow}>
                {t.steam}
              </LinkButton>
            </>
          }
        >
          <p>{t.text}</p>
          {cart.balance !== null && cart.balance < cart.total && <Note tone="warn">{t.poor(format.money(cart.balance))}</Note>}
        </Dialog>
      )}
    </>
  )
}
