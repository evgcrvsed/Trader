import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, CircleCheck, LogIn, X } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { request } from '@/api/client'
import { useAccounts } from '@/api/queries'
import type { Account } from '@/api/types'
import { LanguageSwitch } from '@/app/LanguageSwitch'
import { Ear } from '@/brand/Ear'
import { defineTexts, useFormat } from '@/i18n'
import { AccountFields } from '@/pages/account/AccountFields'
import { useAccountForm } from '@/pages/account/useAccountForm'
import { Button, LinkButton, Note } from '@/ui'

import css from './WelcomePage.module.css'

const useTexts = defineTexts(
  {
    title: 'Добавь аккаунт Steam',
    hint: 'От его имени бот будет продавать, покупать и выбивать карточки',
    enter: 'Войти в Steam',
    entering: 'Вхожу в Steam, это до минуты…',
    failed: 'Войти не получилось',
    done: 'Вход выполнен',
    balance: (sum: string) => `На балансе ${sum}`,
    next: 'Дальше увидишь, что умеет бот. Сначала включена только продажа, остальное включишь, когда захочешь',
    transferred: 'Аккаунт и настройки перенесены',
    transferredHint: 'Файл переноса теперь лучше удалить: в нём пароль и ключи. Закупку и карточки на новом месте нужно включить заново',
    start: 'Что умеет бот',
    close: 'Закрыть',
  },
  {
    title: 'Add your Steam account',
    hint: 'The bot will sell, buy and farm cards on its behalf',
    enter: 'Sign in to Steam',
    entering: 'Signing in to Steam, up to a minute…',
    failed: 'Could not sign in',
    done: 'Signed in',
    balance: (sum: string) => `Balance ${sum}`,
    next: 'Next you will see what the bot can do. Only selling is on at first, turn on the rest whenever you like',
    transferred: 'The account and the settings are moved',
    transferredHint: 'Better delete the transfer file now: it holds the password and the keys. Buying and cards have to be turned on again in the new place',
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
  const hasOthers = Boolean(useAccounts().data?.length)
  const { form, set, errors, save, account } = useAccountForm()
  const [entered, setEntered] = useState<Account | null>(null)
  const enter = useMutation({ mutationFn: save, onSuccess: setEntered })
  const transfer = useMutation({ mutationFn: (content: unknown) => request('POST', '/accounts/import', content) })

  const open = async () => {
    await client.invalidateQueries()
    navigate('/')
  }

  const success = entered
    ? { title: entered.nickname || entered.login, text: entered.balance === null ? '' : t.balance(format.money(entered.balance)), hint: hasOthers ? '' : t.next, avatar: entered.avatar }
    : transfer.isSuccess
      ? { title: t.transferred, text: '', hint: t.transferredHint, avatar: '' }
      : null
  const error = enter.error ?? transfer.error

  return (
    <div className={css.page}>
      <header>
        <Ear size={44} />
        <LanguageSwitch />
        {hasOthers && !success && <LinkButton to="/settings" look="quiet" icon={X} aria-label={t.close} />}
      </header>

      {success ? (
        <section className={css.success}>
          {success.avatar ? <img src={success.avatar} alt="" /> : <CircleCheck size={72} strokeWidth={1.4} />}
          {entered && (
            <span className={css.mark}>
              <CircleCheck size={18} />
              {t.done}
            </span>
          )}
          <h1>{success.title}</h1>
          {success.text && <p className={css.balance}>{success.text}</p>}
          {success.hint && <p>{success.hint}</p>}
          <Button look="main" icon={ArrowRight} onClick={open}>
            {t.start}
          </Button>
        </section>
      ) : (
        <form
          className={css.form}
          onSubmit={(event) => {
            event.preventDefault()
            enter.mutate()
          }}
        >
          <div>
            <h1>{t.title}</h1>
            <p>{t.hint}</p>
          </div>
          <AccountFields form={form} set={set} errors={errors} saved={account} onTransfer={(file) => transfer.mutate(file.content)} />
          {error && (
            <Note tone="bad" title={t.failed}>
              {error.message}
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
