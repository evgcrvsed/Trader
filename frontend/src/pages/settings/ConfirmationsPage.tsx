import { useQueryClient } from '@tanstack/react-query'
import { ArrowLeftRight, Check, RefreshCw, ShieldCheck, ShieldQuestionMark, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { useSearchParams } from 'react-router'

import { ApiError, request } from '@/api/client'
import { useAccounts, useAction, useConfirmations } from '@/api/queries'
import type { Confirmation } from '@/api/types'
import { defineTexts } from '@/i18n'
import { Badge, Button, Card, Empty, Picker, QueryState, useConfirm, useToast } from '@/ui'

import css from './ConfirmationsPage.module.css'
import { Row, Rows } from './Row'
import { SettingsFrame } from './SettingsFrame'

const useTexts = defineTexts(
  {
    title: 'Что ждёт твоего ответа',
    about: 'Перед обменом или входом Steam просит подтвердить, что это ты. Ответить можно прямо тут, без телефона. Свои лоты и покупки бот подтверждает сам.',
    account: 'Аккаунт',
    refresh: 'Обновить',
    asking: 'Спрашиваю у Steam…',
    askingHint: 'Обычно это несколько секунд',
    empty: 'Подтверждать нечего',
    emptyHint: 'Когда начнёшь обмен или вход в Steam, вернись сюда и нажми «Обновить»',
    beware: 'Если что-то из списка не узнаёшь, отклони.',
    trade: 'обмен',
    accept: 'Подтвердить',
    decline: 'Отклонить',
    accepted: 'Подтверждено',
    declined: 'Отклонено',
    tradeTitle: 'Подтвердить обмен?',
    tradeText: 'Вещи сразу уйдут другому человеку. Вернуть их потом нельзя.',
    tradeConfirm: 'Подтвердить обмен',
  },
  {
    title: 'What is waiting for your answer',
    about: 'Before a trade or a sign-in Steam asks you to confirm that it is you. You can answer right here, without the phone. The bot confirms its own listings and purchases itself.',
    account: 'Account',
    refresh: 'Refresh',
    asking: 'Asking Steam…',
    askingHint: 'It usually takes a few seconds',
    empty: 'Nothing to confirm',
    emptyHint: 'When you start a trade or sign in to Steam, come back here and press Refresh',
    beware: 'If you do not recognize something on the list, decline it.',
    trade: 'trade',
    accept: 'Confirm',
    decline: 'Decline',
    accepted: 'Confirmed',
    declined: 'Declined',
    tradeTitle: 'Confirm the trade?',
    tradeText: 'The items will go to the other person at once. You cannot get them back.',
    tradeConfirm: 'Confirm the trade',
  },
)

/** Отвечает Steam на запрос и убирает его из списка. По одному за раз: каждый ответ — это несколько обращений к Steam. */
function useAnswer(account: number) {
  const t = useTexts()
  const toast = useToast()
  const client = useQueryClient()
  return useAction(async ({ row, isAccepted }: { row: Confirmation; isAccepted: boolean }) => {
    const forget = () => client.setQueryData<Confirmation[]>(['confirmations', account], (rows) => rows?.filter(({ id }) => id !== row.id))
    try {
      await request('POST', `/accounts/${account}/confirmations/${row.id}`, { accept: isAccepted })
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) forget() // на него уже ответили в телефоне
      throw error
    }
    forget()
    toast.show(isAccepted ? t.accepted : t.declined)
  })
}

function ConfirmationList({ account, rows }: { account: number; rows: Confirmation[] }) {
  const t = useTexts()
  const confirm = useConfirm()
  const answer = useAnswer(account)
  const sent = answer.isPending ? answer.variables : undefined

  const accept = async (row: Confirmation) => {
    const text = `${row.title}\n${row.text}\n\n${t.tradeText}`
    if (row.is_trade && !(await confirm({ title: t.tradeTitle, text, confirm: t.tradeConfirm, isDanger: true }))) return
    answer.mutate({ row, isAccepted: true })
  }

  if (rows.length === 0) {
    return (
      <Empty icon={ShieldCheck} title={t.empty}>
        {t.emptyHint}
      </Empty>
    )
  }
  return (
    <Rows>
      {rows.map((row) => {
        const isSent = sent?.row.id === row.id
        return (
          <Row
            key={row.id}
            icon={row.is_trade ? ArrowLeftRight : ShieldQuestionMark}
            title={row.title}
            badge={row.is_trade && <Badge>{t.trade}</Badge>}
            actions={
              <>
                <Button icon={Check} isBusy={isSent && sent.isAccepted} disabled={answer.isPending} onClick={() => accept(row)}>
                  {t.accept}
                </Button>
                <Button look="quiet" icon={X} isBusy={isSent && !sent.isAccepted} disabled={answer.isPending} onClick={() => answer.mutate({ row, isAccepted: false })}>
                  {t.decline}
                </Button>
              </>
            }
          >
            {row.text}
          </Row>
        )
      })}
    </Rows>
  )
}

function Confirmations({ account, picker }: { account: number; picker: ReactNode }) {
  const t = useTexts()
  const client = useQueryClient()
  const query = useConfirmations(account)
  return (
    <Card
      title={t.title}
      icon={ShieldCheck}
      actions={
        <>
          {picker}
          {!query.isError && (
            <Button icon={RefreshCw} disabled={query.isFetching} onClick={() => client.resetQueries({ queryKey: ['confirmations', account] })}>
              {t.refresh}
            </Button>
          )}
        </>
      }
    >
      <p className={css.about}>
        {t.about} {Boolean(query.data?.length) && t.beware}
      </p>
      {query.isPending ? (
        <div className={css.asking}>
          <Empty icon={ShieldCheck} title={t.asking}>
            {t.askingHint}
          </Empty>
        </div>
      ) : (
        <QueryState query={query}>{(rows) => <ConfirmationList account={account} rows={rows} />}</QueryState>
      )}
    </Card>
  )
}

/** Запросы Steam Guard, на которые отвечает владелец: обмен, вход с нового устройства. */
export function ConfirmationsPage() {
  const t = useTexts()
  const accounts = useAccounts()
  const [params, setParams] = useSearchParams()
  return (
    <SettingsFrame>
      <QueryState query={accounts}>
        {(all) => {
          const account = all.find(({ id }) => String(id) === params.get('account')) ?? all.find((one) => one.is_trading) ?? all[0]
          const options = all.map((one) => ({ value: String(one.id), label: one.nickname || one.login }))
          return (
            account && (
              <Confirmations
                key={account.id}
                account={account.id}
                picker={all.length > 1 && <Picker label={t.account} value={String(account.id)} onChange={(id) => setParams({ account: id }, { replace: true })} options={options} />}
              />
            )
          )
        }}
      </QueryState>
    </SettingsFrame>
  )
}
