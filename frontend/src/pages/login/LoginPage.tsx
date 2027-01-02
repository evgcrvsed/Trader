import { LogIn } from 'lucide-react'
import { useState } from 'react'

import { ApiError } from '@/api/client'
import { useLogin } from '@/api/queries'
import type { Session } from '@/api/types'
import { LanguageSwitch } from '@/app/LanguageSwitch'
import { Logo } from '@/brand/Logo'
import { defineTexts, useLanguage, type Language } from '@/i18n'
import { Button, Note, PasswordField } from '@/ui'

import css from './LoginPage.module.css'

const SERVER_COMMAND = 'bash asfextended.sh password'
const HOME_COMMAND = 'docker compose -p asfextended exec bot python main.py set-password'

const useTexts = defineTexts(
  {
    enter: 'Войти',
    password: 'Пароль',
    newPassword: 'Придумай пароль',
    newHint: (length: number) => `Он закроет кабинет от посторонних. От ${length} символов`,
    repeat: 'Ещё раз',
    create: 'Сохранить и войти',
    noPassword: 'Пароль ещё не задан. Кабинет открыт в интернет, поэтому задай его на сервере командой:',
    forgot: 'Забыл пароль?',
    newOnServer: 'Задай новый на сервере командой:',
    newAtHome: 'Задай новый на компьютере, где работает бот. В меню «Пуск» открой PowerShell, вставь команду и нажми Enter:',
    thenType: (length: number) => `Потом впиши новый пароль, от ${length} символов, и снова нажми Enter`,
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
    newHint: (length: number) => `It keeps strangers out of the dashboard. At least ${length} characters`,
    repeat: 'Once more',
    create: 'Save and log in',
    noPassword: 'There is no password yet. The dashboard is open to the internet, so set it on the server with this command:',
    forgot: 'Forgot the password?',
    newOnServer: 'Set a new one on the server with this command:',
    newAtHome: 'Set a new one on the computer where the bot runs. Open PowerShell from the Start menu, paste the command and press Enter:',
    thenType: (length: number) => `Then type a new password, at least ${length} characters, and press Enter again`,
    errors: {
      wrong: 'Wrong password',
      wait: 'Too many wrong passwords. Try again in 15 minutes',
      short: 'The password is too short',
      differ: 'The passwords are different',
      offline: 'The dashboard is not answering. Check that Docker Desktop is running',
    } as Record<string, string>,
  },
)

/** Сменить забытый пароль можно только там, где работает бот: иначе это сделал бы и чужой. */
function Forgot({ session }: { session: Session }) {
  const t = useTexts()
  return (
    <details className={css.forgot}>
      <summary>{t.forgot}</summary>
      <p>{session.is_public ? t.newOnServer : t.newAtHome}</p>
      <code>{session.is_public ? SERVER_COMMAND : HOME_COMMAND}</code>
      {!session.is_public && <p>{t.thenType(session.min_length)}</p>}
    </details>
  )
}

/** Вход. Самый первый задаёт пароль. */
export function LoginPage({ session }: { session: Session }) {
  const t = useTexts()
  const { language } = useLanguage()
  const [chosen, setChosen] = useState<Language>()
  const login = useLogin()
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [mistake, setMistake] = useState<string>()

  const failure = login.error && (login.error instanceof ApiError && login.error.status ? login.error.message : 'offline')
  const error = mistake ?? failure ?? undefined
  const submit = () => {
    const found = !session.is_new ? undefined : password.length < session.min_length ? 'short' : password !== repeat ? 'differ' : undefined
    setMistake(found)
    if (found) return
    login.mutate({
      password,
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      language: chosen ?? (session.is_new ? language : undefined), // язык браузера не повод менять язык бота: вдруг зашли с чужого телефона
    })
  }
  const type = (save: (text: string) => void) => (text: string) => {
    save(text)
    setMistake(undefined) // пароль поправили, прежняя ошибка уже не про него
    login.reset()
  }

  return (
    <div className={css.page}>
      <Logo width={230} />
      {session.is_new && session.is_public ? (
        <div className={css.form}>
          <Note tone="warn">
            {t.noPassword}
            <code>{SERVER_COMMAND}</code>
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
            onChange={type(setPassword)}
            autoComplete={session.is_new ? 'new-password' : 'current-password'}
            autoFocus
          />
          {session.is_new && (
            <PasswordField label={t.repeat} error={error === 'differ' ? t.errors.differ : undefined} value={repeat} onChange={type(setRepeat)} autoComplete="new-password" />
          )}
          <Button look="main" type="submit" icon={LogIn} isBusy={login.isPending} disabled={!password}>
            {session.is_new ? t.create : t.enter}
          </Button>
          {!session.is_new && <Forgot session={session} />}
        </form>
      )}
      <LanguageSwitch onChoose={setChosen} />
    </div>
  )
}
