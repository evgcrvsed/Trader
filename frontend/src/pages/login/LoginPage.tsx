import { LogIn } from 'lucide-react'
import { useState } from 'react'

import { ApiError } from '@/api/client'
import { useLogin } from '@/api/queries'
import type { Session } from '@/api/types'
import { LanguageSwitch } from '@/app/LanguageSwitch'
import { Logo } from '@/brand/Logo'
import { defineTexts, useLanguage } from '@/i18n'
import { Button, Note, PasswordField } from '@/ui'

import css from './LoginPage.module.css'

const useTexts = defineTexts(
  {
    enter: 'Войти',
    password: 'Пароль',
    newPassword: 'Придумай пароль',
    newHint: (length: number) => `Он закроет кабинет от посторонних. От ${length} символов`,
    repeat: 'Ещё раз',
    create: 'Сохранить и войти',
    noPassword: 'Пароль ещё не задан. Кабинет открыт в интернет, поэтому задай его на сервере командой:',
    errors: {
      wrong: 'Неверный пароль',
      wait: 'Слишком много неверных паролей. Попробуй через 15 минут',
      short: 'Пароль слишком короткий',
      differ: 'Пароли не совпадают',
      offline: 'Кабинет не отвечает. Проверь, запущен ли Docker Desktop',
    } as Record<string, string>,
  },
  {
    enter: 'Log in',
    password: 'Password',
    newPassword: 'Choose a password',
    newHint: (length: number) => `It keeps strangers out of the cabinet. At least ${length} characters`,
    repeat: 'Once more',
    create: 'Save and log in',
    noPassword: 'There is no password yet. The cabinet is open to the internet, so set it on the server with this command:',
    errors: {
      wrong: 'Wrong password',
      wait: 'Too many wrong passwords. Try again in 15 minutes',
      short: 'The password is too short',
      differ: 'The passwords are different',
      offline: 'The cabinet is not answering. Check that Docker Desktop is running',
    } as Record<string, string>,
  },
)

/** Вход. Самый первый задаёт пароль. */
export function LoginPage({ session }: { session: Session }) {
  const t = useTexts()
  const { language } = useLanguage()
  const login = useLogin()
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [mistake, setMistake] = useState<string>()

  const failure = login.error && (login.error instanceof ApiError && login.error.status ? login.error.message : 'offline')
  const error = mistake ?? failure ?? undefined
  const submit = () => {
    const found = !session.is_new ? undefined : password.length < session.min_length ? 'short' : password !== repeat ? 'differ' : undefined
    setMistake(found)
    if (!found) login.mutate({ password, timezone: Intl.DateTimeFormat().resolvedOptions().timeZone, language })
  }

  return (
    <div className={css.page}>
      <Logo width={230} />
      {session.is_new && session.is_public ? (
        <div className={css.form}>
          <Note tone="warn">
            {t.noPassword}
            <code>bash trader.sh password</code>
          </Note>
        </div>
      ) : (
        <form
          className={css.form}
          onSubmit={(event) => {
            event.preventDefault()
            submit()
          }}
        >
          <PasswordField
            label={session.is_new ? t.newPassword : t.password}
            hint={session.is_new ? t.newHint(session.min_length) : undefined}
            error={error === 'differ' ? undefined : error && (t.errors[error] ?? error)}
            value={password}
            onChange={setPassword}
            autoComplete={session.is_new ? 'new-password' : 'current-password'}
            autoFocus
          />
          {session.is_new && (
            <PasswordField label={t.repeat} error={error === 'differ' ? t.errors.differ : undefined} value={repeat} onChange={setRepeat} autoComplete="new-password" />
          )}
          <Button look="main" type="submit" icon={LogIn} isBusy={login.isPending} disabled={!password}>
            {session.is_new ? t.create : t.enter}
          </Button>
        </form>
      )}
      <LanguageSwitch isSaved={false} />
    </div>
  )
}
