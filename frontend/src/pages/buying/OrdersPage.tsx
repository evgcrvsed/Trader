import { OrdersList } from './OrdersList'

/** Заявки, которые уже стоят в Steam. */
export function OrdersPage() {
  return <OrdersList show="standing" />
}
