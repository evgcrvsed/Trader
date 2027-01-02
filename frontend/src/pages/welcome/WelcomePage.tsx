import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, CircleCheck, LogIn, Settings, X } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { ApiError } from '@/api/client'
import { useAccounts } from '@/api/queries'
import type { Account } from '@/api/types'
import { LanguageSwitch } from '@/app/LanguageSwitch'
import { Ear } from '@/brand/Ear'
import { defineTexts, useFormat } from '@/i18n'
import { AccountFields } from '@/pages/account/AccountFields'
import type { Transfer } from '@/pages/account/steamFile'
import { useAccountForm } from '@/pages/account/useAccountForm'
import { Button, LinkButton, Note } from '@/ui'
import { useErrorText } from '@/ui/errors'

import css from './WelcomePage.module.css'

const useTexts = defineTexts(
  {
    title: 'Добавь аккаунт Steam',
    hint: 'От его имени бот будет продавать, покупать и выбивать карточки',
    enter: 'Войти в Steam',
    entering: 'Вхожу в Steam, это до минуты…',
    failed: 'Войти не получилось',
    kept: 'Аккаунт уже сохранён. Поправь, что не так, и нажми «Войти в Steam» ещё раз. Можно и позже, в настройках',
    toSettings: 'Открыть настройки',
    done: 'Вход выполнен',
    balance: (sum: string) => `На балансе ${sum}`,
    next: 'Дальше увидишь, что умеет бот. Сначала включена только продажа, остальное включишь, когда захочешь',
    transferred: 'Аккаунт и настройки перенесены. Файл переноса теперь лучше удалить: в нём пароль и ключи. Карточки и всё, что тратит деньги, на новом месте нужно включить заново',
    start: 'Что умеет бот',
    close: 'Закрыть',
  },
  {
    title: 'Add your Steam account',
    hint: 'The bot will sell, buy and farm cards on its behalf',
    enter: 'Sign in to Steam',
    entering: 'Signing in to Steam, up to a minute…',
    failed: 'Could not sign in',
    kept: 'The account is already saved. Correct what is wrong and press “Sign in to Steam” again. You can also do it later in the settings',
    toSettings: 'Open the settings',
    done: 'Signed in',
    balance: (sum: string) => `Balance ${sum}`,
    next: 'Next you will see what the bot can do. Only selling is on at first, turn on the rest whenever you like',
    transferred: 'The account and the settings are moved. Better delete the transfer file now: it holds the password and the keys. Cards and everything that spends money have to be turned on again in the new place',
    start: 'What the bot can do',
    close: 'Close',
  },
)

/** Первое, что видит новый владелец: добавить аккаунт и сразу убедиться, что бот вошёл. */
export function WelcomePage() {
  const t = useTexts()
  const format = useFormat()
  const client = useQueryClient()
  const navigate = useNavigate()
  const getText = useErrorText()
  const accounts = useAccounts().data ?? []
  const { form, set, errors, save, transfer, account } = useAccountForm()
  const isFirst = accounts.every(({ id }) => id === account?.id) // после неудачного входа у новичка в списке уже есть этот самый аккаунт
  const [moved, setMoved] = useState('') // логин из файла переноса
  const [entered, setEntered] = useState<Account | null>(null)
  const enter = useMutation({
    mutationFn: (file: Transfer | null) => (file ? transfer(file) : save()),
    onSuccess: setEntered,
    onSettled: () => client.invalidateQueries({ queryKey: ['accounts'] }),
  })
  const isTaken = enter.error instanceof ApiError && enter.error.status === 409

  const open = async () => {
    await client.invalidateQueries()
    navigate('/')
  }

  const hint = entered?.login === moved ? t.transferred : isFirst && t.next

  return (
    <div className={css.page}>
      <header>
        <Ear size={44} />
        <LanguageSwitch />
        {accounts.length > 0 && !entered && <LinkButton to="/settings" look="quiet" icon={X} aria-label={t.close} />}
      </header>

      {entered ? (
        <section className={css.success}>
          {entered.avatar ? <img src={entered.avatar} alt="" /> : <CircleCheck size={72} strokeWidth={1.4} />}
          <span className={css.mark}>
            <CircleCheck size={18} />
            {t.done}
          </span>
          <h1>{entered.nickname || entered.login}</h1>
          {entered.balance !== null && <p className={css.balance}>{t.balance(format.money(entered.balance))}</p>}
          {hint && <p>{hint}</p>}
          <Button look="main" icon={ArrowRight} onClick={open}>
            {t.start}
          </Button>
        </section>
      ) : (
        <form
          className={css.form}
          onSubmit={(event) => {
            event.preventDefault()
            enter.mutate(null)
          }}
        >
          <div>
            <h1>{t.title}</h1>
            <p>{t.hint}</p>
          </div>
          <AccountFields
            form={form}
            set={set}
            errors={errors}
            saved={account}
            onTransfer={(file) => {
              setMoved(file.login)
              enter.mutate(file)
            }}
          />
          {enter.error && (
            <Note
              tone="bad"
              title={t.failed}
              action={
                (account || isTaken) && (
                  <LinkButton to="/settings" size="small" icon={Settings}>
                    {t.toSettings}
                  </LinkButton>
                )
              }
            >
              <p>{getText(enter.error)}</p>
              {account && <p>{t.kept}</p>}
            </Note>
          )}
          <Button look="main" type="submit" icon={LogIn} isBusy={enter.isPending}>
            {enter.isPending ? t.entering : t.enter}
          </Button>
        </form>
      )}
    </div>
  )
}
