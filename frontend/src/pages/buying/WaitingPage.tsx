import { OrdersList } from './OrdersList'

/** Заявки, до которых у бота ещё не дошла очередь. */
export function WaitingPage() {
  return <OrdersList show="waiting" />
}
