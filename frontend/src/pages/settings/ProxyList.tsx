import { useQueryClient } from '@tanstack/react-query'
import { RefreshCw, UserRound, Waypoints } from 'lucide-react'

import { request } from '@/api/client'
import { useAccounts, useAction } from '@/api/queries'
import type { Account, Proxies, Proxy } from '@/api/types'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { Badge, Button, Card, Dot, LinkButton, Note, Progress } from '@/ui'

import css from './ProxyList.module.css'

const useTexts = defineTexts(
  {
    ways: {
      direct: { title: 'Аккаунт ходит в Steam без прокси', text: 'Продажа, заявки и вход идут с адреса этого компьютера. Так и нужно, пока Steam его не ограничивает' },
      fixed: { title: 'Аккаунт ходит в Steam через прокси', text: 'Сменить прокси или вернуться на адрес этого компьютера можно в настройках аккаунта' },
      auto: { title: 'Аккаунт сам берёт рабочий прокси из списка', text: 'Если прокси замолчит, бот возьмёт следующий. Поменять это можно в настройках аккаунта' },
    },
    account: 'К аккаунту',
    alive: (count: number, total: number) => `Живы ${ru.number(count)} из ${ru.number(total)}`,
    checkedAt: (when: string) => `проверял ${when}, дальше проверяю сам раз в час`,
    checking: (done: number, total: number) => `Проверяю: готово ${ru.number(done)} из ${ru.number(total)}`,
    check: 'Проверить сейчас',
    edit: 'Изменить список',
    owner: (login: string) => `аккаунт ${login}`,
    latency: (latency: number) => `${ru.number(latency)}${ru.NBSP}мс`,
    unchecked: 'проверяю…',
    refused: 'только цены',
    refusedTitle: (count: number, total: number) => `Страницы предметов Steam отдаёт ${ru.number(total - count)} из ${ru.number(total)} прокси`,
    refusedText:
      'Остальным он с первого запроса отвечает «не частить»: скорее всего, этими адресами до нас уже кто-то пользовался. Цены бот узнаёт и через них, а продажи только через остальные. Если продавец прокси может такие заменить, парсер пойдёт быстрее',
  },
  {
    ways: {
      direct: { title: 'The account goes to Steam without a proxy', text: 'Selling, orders and sign-in use the address of this computer. That is right as long as Steam does not limit it' },
      fixed: { title: 'The account goes to Steam through a proxy', text: 'To change the proxy or go back to the address of this computer, open the account settings' },
      auto: { title: 'The account takes a working proxy from the list itself', text: 'If a proxy goes silent, the bot takes the next one. You can change this in the account settings' },
    },
    account: 'Account settings',
    alive: (count: number, total: number) => `${en.number(count)} of ${en.number(total)} alive`,
    checkedAt: (when: string) => `checked ${when}, the bot checks them every hour`,
    checking: (done: number, total: number) => `Checking: ${en.number(done)} of ${en.number(total)} done`,
    check: 'Check now',
    edit: 'Edit the list',
    owner: (login: string) => `account ${login}`,
    latency: (latency: number) => `${en.number(latency)}${en.NBSP}ms`,
    unchecked: 'checking…',
    refused: 'prices only',
    refusedTitle: (count: number, total: number) => `Steam gives item pages to ${en.number(total - count)} of ${en.number(total)} proxies`,
    refusedText:
      'It answers the others with “too many requests” from the very first one: most likely somebody used these addresses before us. The bot still learns prices through them, but it can read sales only through the rest. If the proxy seller can replace such addresses, the scanner will work faster',
  },
)

/** Через что ходит сам аккаунт и где это меняют. */
function Way({ accounts }: { accounts: Account[] }) {
  const t = useTexts()
  const way = accounts.some(({ proxy }) => proxy === 'auto') ? 'auto' : accounts.some(({ proxy }) => proxy) ? 'fixed' : 'direct'
  return (
    <Note
      title={t.ways[way].title}
      action={
        <LinkButton to="/settings" size="small" icon={UserRound}>
          {t.account}
        </LinkButton>
      }
    >
      {t.ways[way].text}
    </Note>
  )
}

function ProxyRow({ proxy }: { proxy: Proxy }) {
  const t = useTexts()
  const tone = proxy.is_working === null ? 'plain' : proxy.is_working ? 'good' : 'bad'
  return (
    <li>
      <Dot tone={tone} isLive={proxy.is_working === null} />
      <span>{proxy.label}</span>
      {proxy.owners.map((login) => (
        <Badge key={login}>{t.owner(login)}</Badge>
      ))}
      {proxy.is_refused && <Badge>{t.refused}</Badge>}
      <small>{proxy.is_working === null ? t.unchecked : proxy.is_working ? t.latency(proxy.latency ?? 0) : proxy.error}</small>
    </li>
  )
}

/** Список прокси: сколько живых и какие нет. Проверяет их сам бот. */
export function ProxyList({ proxies, onEdit }: { proxies: Proxy[]; onEdit: () => void }) {
  const t = useTexts()
  const format = useFormat()
  const client = useQueryClient()
  const accounts = useAccounts().data
  const check = useAction(() => request<Proxies>('POST', '/proxies/check'), { onSuccess: (saved) => client.setQueryData(['proxies'], saved) })
  const alive = proxies.filter((proxy) => proxy.is_working).length
  const refused = proxies.filter((proxy) => proxy.is_working && proxy.is_refused).length
  const checked = proxies.filter((proxy) => proxy.is_working !== null)
  const isChecking = checked.length < proxies.length
  const last = checked.map((proxy) => proxy.checked_at).filter((time) => time !== null).sort().at(-1)
  const dead = (proxy: Proxy) => Number(proxy.is_working === false) // неживые в конце

  return (
    <>
      {accounts && <Way accounts={accounts} />}
      <Card
        title={t.alive(alive, proxies.length)}
        hint={isChecking ? t.checking(checked.length, proxies.length) : last && t.checkedAt(format.fromNow(last))}
        icon={Waypoints}
        actions={
          <>
            <Button size="small" icon={RefreshCw} isBusy={check.isPending || isChecking} onClick={() => check.mutate()}>
              {t.check}
            </Button>
            <Button size="small" onClick={onEdit}>
              {t.edit}
            </Button>
          </>
        }
      >
        {refused > 0 && <Note title={t.refusedTitle(refused, alive)}>{t.refusedText}</Note>}
        {isChecking && <Progress value={checked.length} total={proxies.length} label={t.checking(checked.length, proxies.length)} color="var(--accent)" />}
        <ul className={css.proxies}>
          {proxies.toSorted((one, other) => dead(one) - dead(other)).map((proxy) => (
            <ProxyRow key={proxy.id} proxy={proxy} />
          ))}
        </ul>
      </Card>
    </>
  )
}
