import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CircleCheck, CircleDashed, Download, LogIn, Pencil, Play, Plus, Trash2, Truck } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'

import { ApiError, request } from '@/api/client'
import { useAccounts, useAction, useSession, useSettings, useStatus, useTradingSwitch } from '@/api/queries'
import type { Account } from '@/api/types'
import { useSellingQuestion } from '@/app/useSellingQuestion'
import { defineTexts, en, ru, useFormat } from '@/i18n'
import { AccountFields } from '@/pages/account/AccountFields'
import { useAccountForm } from '@/pages/account/useAccountForm'
import { Badge, Button, Card, LinkButton, Note, QueryState, useConfirm, useToast } from '@/ui'
import { useErrorText } from '@/ui/errors'

import { AccountCode } from './AccountCode'
import css from './AccountPage.module.css'
import { SettingsFrame } from './SettingsFrame'

const useTexts = defineTexts(
  {
    signed: 'Вход выполнен',
    notSigned: 'Вход не проверен',
    checked: (when: string) => `Проверен ${when}`,
    lastTry: (when: string) => `Последняя проверка ${when}`,
    balance: (sum: string) => `На балансе ${sum}`,
    check: 'Проверить вход',
    checking: 'Вхожу в Steam, это до минуты…',
    checkedNow: (name: string) => `Бот вошёл в Steam как ${name}`,
    failed: 'Войти не получилось',
    works: {
      login: 'Сам входит в Steam: пароль сохранён',
      guard: 'Сам вводит код и подтверждает продажи: ключи Steam Guard на месте',
      unproven: 'Пароль и ключи сохранены. Подходят ли они, станет ясно после проверки входа',
      direct: 'Ходит в Steam напрямую, с этого компьютера',
      proxy: (label: string | null) => (label ? `Ходит в Steam через прокси ${label}` : 'Ходит в Steam через любой рабочий прокси'),
    },
    edit: 'Сменить пароль, ключи или прокси',
    save: 'Сохранить и проверить',
    cancel: 'Отмена',
    move: 'Перенести на другой компьютер или сервер',
    moveHint: 'В файле будет всё: аккаунт, ключи и настройки. На новом месте выбери его вместо файла .maFile',
    download: 'Скачать файл переноса',
    downloadTitle: 'Скачать файл переноса?',
    downloadText: 'В нём пароль и ключи открытым текстом. Никому его не показывай и удали сразу после переноса.\n\nТорговать одним аккаунтом должен один бот, поэтому перед запуском на новом месте останови этот.',
    downloadOrders: (count: number) => `В Steam ${ru.count(count, 'стоит заявка', 'стоят заявки', 'стоит заявок')} на покупку. На новом месте бот о них не узнает, поэтому сначала выключи закупку и дождись, пока он их снимет.`,
    trade: 'Торговать этим аккаунтом',
    tradeTitle: (name: string) => `Торговать аккаунтом ${name}?`,
    start: 'Запустить',
    trading: 'Бот торгует этим аккаунтом',
    remove: 'Удалить аккаунт',
    removeHint: 'Пароль и ключи сотрутся из базы, а история сделок пропадёт',
    removeTitle: (name: string) => `Удалить ${name}?`,
    removeText: 'Пароль и ключи сотрутся, вернуть их можно будет только из файла .maFile. Проверь, что он у тебя сохранён.',
    removeOrders: (count: number) => `В Steam ${ru.count(count, 'стоит заявка', 'стоят заявки', 'стоит заявок')} на покупку. Снять их бот уже не сможет: сначала выключи закупку и подожди.`,
    removed: 'Аккаунт удалён',
    add: 'Добавить ещё аккаунт',
  },
  {
    signed: 'Signed in',
    notSigned: 'Sign-in not checked',
    checked: (when: string) => `Checked ${when}`,
    lastTry: (when: string) => `Last checked ${when}`,
    balance: (sum: string) => `Balance ${sum}`,
    check: 'Check the sign-in',
    checking: 'Signing in to Steam, up to a minute…',
    checkedNow: (name: string) => `The bot signed in to Steam as ${name}`,
    failed: 'Could not sign in',
    works: {
      login: 'Signs in to Steam itself: the password is saved',
      guard: 'Enters the code and confirms sales itself: the Steam Guard keys are here',
      unproven: 'The password and the keys are saved. Whether they fit will be clear after the sign-in check',
      direct: 'Goes to Steam directly, from this computer',
      proxy: (label: string | null) => (label ? `Goes to Steam through the proxy ${label}` : 'Goes to Steam through any working proxy'),
    },
    edit: 'Change the password, keys or proxy',
    save: 'Save and check',
    cancel: 'Cancel',
    move: 'Move to another computer or server',
    moveHint: 'The file holds everything: the account, the keys and the settings. In the new place choose it instead of the .maFile',
    download: 'Download the transfer file',
    downloadTitle: 'Download the transfer file?',
    downloadText: 'It holds the password and the keys as plain text. Do not show it to anyone and delete it right after the move.\n\nOnly one bot may trade with an account, so stop this one before you start the new one.',
    downloadOrders: (count: number) => `${en.count(count, 'buy order is', 'buy orders are')} standing in Steam. The bot in the new place will not know about them, so turn buying off first and wait until they are cancelled.`,
    trade: 'Trade with this account',
    tradeTitle: (name: string) => `Trade with the account ${name}?`,
    start: 'Start',
    trading: 'The bot trades with this account',
    remove: 'Delete the account',
    removeHint: 'The password and the keys are erased from the database, and the deal history is lost',
    removeTitle: (name: string) => `Delete ${name}?`,
    removeText: 'The password and the keys will be erased, and only the .maFile can bring them back. Make sure you have it.',
    removeOrders: (count: number) => `${en.count(count, 'buy order is', 'buy orders are')} standing in Steam. The bot will not be able to cancel them: turn buying off first and wait.`,
    removed: 'The account is deleted',
    add: 'Add another account',
  },
)

function Fact({ isTrue = true, children }: { isTrue?: boolean; children: ReactNode }) {
  const Icon = isTrue ? CircleCheck : CircleDashed
  return (
    <li className={isTrue ? css.true : undefined}>
      <Icon size={18} />
      {children}
    </li>
  )
}

/** Правка данных для входа. */
function EditForm({ account, onClose }: { account: Account; onClose: () => void }) {
  const t = useTexts()
  const toast = useToast()
  const client = useQueryClient()
  const getText = useErrorText()
  const { form, set, errors, save } = useAccountForm(account)
  const submit = useMutation({
    mutationFn: save,
    onSuccess: (checked) => {
      toast.show(t.checkedNow(checked.nickname || checked.login))
      onClose()
    },
    onSettled: () => client.invalidateQueries({ queryKey: ['accounts'] }),
  })
  return (
    <form
      className={css.edit}
      onSubmit={(event) => {
        event.preventDefault()
        submit.mutate()
      }}
    >
      <AccountFields form={form} set={set} errors={errors} saved={account} />
      {submit.error && (
        <Note tone="bad" title={t.failed}>
          {getText(submit.error)}
        </Note>
      )}
      <div className={css.buttons}>
        <Button look="main" type="submit" isBusy={submit.isPending}>
          {submit.isPending ? t.checking : t.save}
        </Button>
        <Button onClick={onClose}>{t.cancel}</Button>
      </div>
    </form>
  )
}

/** isOnly — аккаунт один, и выбирать, каким торговать, не из чего. */
function AccountCard({ account, isOnly }: { account: Account; isOnly: boolean }) {
  const t = useTexts()
  const format = useFormat()
  const toast = useToast()
  const confirm = useConfirm()
  const askToSell = useSellingQuestion()
  const client = useQueryClient()
  const navigate = useNavigate()
  const getText = useErrorText()
  const isPublic = useSession().data?.is_public
  const isSelling = useSettings().data?.switches.selling
  const isOn = useStatus().data?.is_on
  const [isEditing, setIsEditing] = useState(false)
  const trading = useTradingSwitch()
  const name = account.nickname || account.login

  // Бот сразу возьмётся за инвентарь этого аккаунта. Если он занят другим, откажет сервер, и спрашивать не о чем
  const trade = async () => {
    if (isSelling && !isOn && !(await askToSell({ title: t.tradeTitle(name), confirm: t.start }))) return
    trading.mutate({ account: account.id, isOn: true })
  }

  const check = useMutation({
    mutationFn: () => request<Account>('POST', `/accounts/${account.id}/login`),
    onSuccess: (checked) => toast.show(t.checkedNow(checked.nickname || checked.login)),
    onSettled: () => Promise.all(['accounts', 'status'].map((key) => client.invalidateQueries({ queryKey: [key] }))),
  })
  const download = useAction(async () => {
    const response = await fetch(`/api/accounts/${account.id}/export`, { method: 'POST' })
    if (!response.ok) throw new ApiError((await response.json()).detail, response.status)
    const link = document.createElement('a')
    link.href = URL.createObjectURL(await response.blob())
    link.download = `asfextended-${account.login}.json`
    link.click()
    URL.revokeObjectURL(link.href)
  })
  const remove = useAction(() => request('DELETE', `/accounts/${account.id}`), {
    onSuccess: async () => {
      toast.show(t.removed)
      await client.invalidateQueries()
      navigate('/')
    },
  })

  return (
    <>
      <Card>
        <div className={css.head}>
          {account.avatar ? <img src={account.avatar} alt="" /> : <span className={css.letter}>{account.login[0]}</span>}
          <div className={css.who}>
            <h2>{name}</h2>
            <p>
              {account.nickname && `${account.login} · `}
              {account.balance !== null && t.balance(format.money(account.balance))}
            </p>
            <Badge tone={account.is_logged_in ? 'good' : 'plain'}>{account.is_logged_in ? t.signed : t.notSigned}</Badge>
            {account.checked_at && <small>{(account.is_logged_in ? t.checked : t.lastTry)(format.fromNow(account.checked_at))}</small>}
          </div>
          <Button icon={LogIn} isBusy={check.isPending} onClick={() => check.mutate()}>
            {check.isPending ? t.checking : t.check}
          </Button>
        </div>
        {check.error && (
          <Note tone="bad" title={t.failed}>
            {getText(check.error)}
          </Note>
        )}
        <ul className={css.facts}>
          {account.is_logged_in ? (
            <>
              <Fact>{t.works.login}</Fact>
              <Fact>{t.works.guard}</Fact>
            </>
          ) : (
            <Fact isTrue={false}>{t.works.unproven}</Fact>
          )}
          <Fact>{account.proxy ? t.works.proxy(account.proxy_label) : t.works.direct}</Fact>
          {!isOnly && account.is_trading && <Fact>{t.trading}</Fact>}
        </ul>
        <AccountCode account={account.id} />
        {isEditing ? (
          <EditForm account={account} onClose={() => setIsEditing(false)} />
        ) : (
          <div className={css.buttons}>
            {!isOnly && !account.is_trading && (
              <Button icon={Play} isBusy={trading.isPending} onClick={trade}>
                {t.trade}
              </Button>
            )}
            <Button icon={Pencil} onClick={() => setIsEditing(true)}>
              {t.edit}
            </Button>
          </div>
        )}
      </Card>

      {!isPublic && (
        <Card
          title={t.move}
          hint={t.moveHint}
          icon={Truck}
          actions={
            <Button
              icon={Download}
              isBusy={download.isPending}
              onClick={async () => {
                const text = account.standing_orders ? `${t.downloadOrders(account.standing_orders)}\n\n${t.downloadText}` : t.downloadText
                if (await confirm({ title: t.downloadTitle, text, confirm: t.download })) download.mutate()
              }}
            >
              {t.download}
            </Button>
          }
        />
      )}
      <Card
        title={t.remove}
        hint={t.removeHint}
        icon={Trash2}
        actions={
          <Button
            look="danger"
            isBusy={remove.isPending}
            onClick={async () => {
              const text = account.standing_orders ? `${t.removeOrders(account.standing_orders)}\n\n${t.removeText}` : t.removeText
              if (await confirm({ title: t.removeTitle(name), text, confirm: t.remove, isDanger: true })) remove.mutate()
            }}
          >
            {t.remove}
          </Button>
        }
      />
    </>
  )
}

/** Аккаунт Steam: вошёл ли бот, что он умеет сам, и правка данных для входа. */
export function AccountPage() {
  const t = useTexts()
  const accounts = useAccounts()
  return (
    <SettingsFrame>
      <QueryState query={accounts}>
        {(all) => (
          <>
            {all.map((account) => (
              <AccountCard key={account.id} account={account} isOnly={all.length === 1} />
            ))}
            <div>
              <LinkButton to="/add-account" look="quiet" icon={Plus}>
                {t.add}
              </LinkButton>
            </div>
          </>
        )}
      </QueryState>
    </SettingsFrame>
  )
}
