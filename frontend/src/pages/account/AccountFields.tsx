import { ChevronDown } from 'lucide-react'
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'

import { useProxies } from '@/api/queries'
import type { Account, AccountForm } from '@/api/types'
import { defineTexts } from '@/i18n'
import { FieldGrid, PasswordField, SelectField, Switch, TextField } from '@/ui'

import css from './AccountFields.module.css'
import { GuardFile } from './GuardFile'
import type { GuardKeys, Transfer } from './steamFile'
import type { AccountErrors } from './useAccountForm'

const useTexts = defineTexts(
  {
    guard: 'Ключи Steam Guard',
    guardHint: 'По ним бот сам вводит код при входе и подтверждает продажи. Телефон для этого не нужен',
    keysReady: (login: string) => (login ? `Ключи на месте, аккаунт ${login}` : 'Ключи на месте'),
    keysSaved: 'Ключи уже сохранены',
    otherLogin: (login: string) => `Это ключи другого аккаунта, а логин ниже: ${login}. Выбери его файл или поправь логин`,
    where: 'Где взять этот файл',
    whereSteps: [
      'Он появляется, если Steam Guard подключён через программу Steam Desktop Authenticator на компьютере.',
      'Открой папку этой программы, внутри неё папку maFiles.',
      'Файл называется длинным номером и заканчивается на .maFile.',
      'Если Steam Guard только в телефоне, сначала его нужно перенести в эту программу.',
    ],
    sign: 'Вход в Steam',
    signHint: 'Всё хранится зашифрованным на твоём компьютере и уходит только в Steam',
    login: 'Логин',
    loginHint: 'То, с чем ты входишь в Steam, а не ник',
    password: 'Пароль',
    passwordKept: 'Сохранён. Впиши новый, только если сменился',
    passwordDoubt: 'Сохранён, но войти с ним ещё не получилось. Если ошибся, впиши заново',
    manual: 'Ввести ключи вручную',
    shared: 'Ключ для кодов',
    sharedHint: 'В файле это shared_secret',
    identity: 'Ключ для подтверждений',
    identityHint: 'В файле это identity_secret',
    steamId: 'Номер аккаунта (Steam ID)',
    steamIdHint: '17 цифр, начинается с 7656. В файле это SteamID',
    proxy: 'Ходить в Steam через прокси',
    proxyChoice: 'Через какой адрес',
    direct: 'Напрямую, с этого компьютера',
    auto: 'Через любой рабочий прокси из списка',
    fallback: 'Если прокси не отвечает, работать напрямую',
  },
  {
    guard: 'Steam Guard keys',
    guardHint: 'With them the bot enters the code and confirms sales itself. No phone needed',
    keysReady: (login: string) => (login ? `The keys are here, account ${login}` : 'The keys are here'),
    keysSaved: 'The keys are already saved',
    otherLogin: (login: string) => `These are the keys of another account, and the login below is ${login}. Choose its file or correct the login`,
    where: 'Where to find this file',
    whereSteps: [
      'It exists if Steam Guard is connected through the program Steam Desktop Authenticator on your computer.',
      'Open the folder of that program and the maFiles folder inside it.',
      'The file is named with a long number and ends with .maFile.',
      'If Steam Guard lives only in your phone, move it to that program first.',
    ],
    sign: 'Steam sign-in',
    signHint: 'Everything is stored encrypted on your computer and goes only to Steam',
    login: 'Login',
    loginHint: 'What you sign in to Steam with, not your nickname',
    password: 'Password',
    passwordKept: 'Saved. Enter a new one only if it has changed',
    passwordDoubt: 'Saved, but no sign-in has worked with it yet. If it is wrong, enter it again',
    manual: 'Enter the keys by hand',
    shared: 'Key for codes',
    sharedHint: 'shared_secret in the file',
    identity: 'Key for confirmations',
    identityHint: 'identity_secret in the file',
    steamId: 'Account number (Steam ID)',
    steamIdHint: '17 digits, starts with 7656. SteamID in the file',
    proxy: 'Go to Steam through a proxy',
    proxyChoice: 'Through which address',
    direct: 'Directly, from this computer',
    auto: 'Through any working proxy from the list',
    fallback: 'If the proxy does not answer, work directly',
  },
)

interface AccountFieldsProps {
  form: AccountForm
  set: (changes: Partial<AccountForm>) => void
  errors: AccountErrors
  saved?: Account
  onTransfer?: (file: Transfer) => void
}

/** Строка, за которой спрятано то, что нужно редко. */
function More({ title, isOpen, children }: { title: string; isOpen?: boolean; children: ReactNode }) {
  const details = useRef<HTMLDetailsElement>(null)
  useLayoutEffect(() => {
    if (isOpen) details.current!.open = true // только открываем: закрывшись само, оно спрятало бы поле, в котором печатают
  }, [isOpen])
  return (
    <details className={css.more} ref={details}>
      <summary>
        {title}
        <ChevronDown size={18} />
      </summary>
      <div>{children}</div>
    </details>
  )
}

/** Всё, что нужно для входа: файл с ключами, логин и пароль. Редкое свёрнуто. */
export function AccountFields({ form, set, errors, saved, onTransfer }: AccountFieldsProps) {
  const t = useTexts()
  const proxies = useProxies().data?.proxies ?? []
  const hasKeys = Boolean(form.shared_secret && form.identity_secret)
  const hasKeyErrors = Boolean(errors.shared_secret || errors.identity_secret || errors.steam_id)
  const [owner, setOwner] = useState('') // чьи ключи, по словам самого файла
  const login = form.login.trim()
  const isOther = hasKeys && owner !== '' && login !== '' && owner.toLowerCase() !== login.toLowerCase()

  const take = (keys: GuardKeys) => {
    setOwner(keys.login)
    set({ shared_secret: keys.shared_secret, identity_secret: keys.identity_secret, steam_id: keys.steam_id || form.steam_id, login: login || keys.login })
  }

  return (
    <div className={css.fields}>
      <fieldset>
        <legend>{t.guard}</legend>
        <p>{t.guardHint}</p>
        <GuardFile
          onKeys={take}
          onTransfer={onTransfer}
          done={hasKeys ? t.keysReady(owner) : saved ? t.keysSaved : undefined}
          doubt={isOther ? t.otherLogin(login) : undefined}
        />
        <More title={t.where}>
          <ol className={css.steps}>
            {t.whereSteps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        </More>
        <More title={t.manual} isOpen={hasKeyErrors}>
          <FieldGrid>
            <PasswordField label={t.shared} hint={t.sharedHint} error={errors.shared_secret} value={form.shared_secret ?? ''} onChange={(value) => set({ shared_secret: value || null })} />
            <PasswordField label={t.identity} hint={t.identityHint} error={errors.identity_secret} value={form.identity_secret ?? ''} onChange={(value) => set({ identity_secret: value || null })} />
            <TextField label={t.steamId} hint={t.steamIdHint} error={errors.steam_id} inputMode="numeric" value={form.steam_id} onChange={(value) => set({ steam_id: value })} />
          </FieldGrid>
        </More>
      </fieldset>

      <fieldset>
        <legend>{t.sign}</legend>
        <p>{t.signHint}</p>
        <FieldGrid>
          <TextField label={t.login} hint={t.loginHint} error={errors.login} value={form.login} onChange={(value) => set({ login: value })} autoCapitalize="none" spellCheck={false} />
          <PasswordField
            label={t.password}
            hint={saved && (saved.is_logged_in ? t.passwordKept : t.passwordDoubt)}
            error={errors.password}
            autoComplete="new-password"
            value={form.password ?? ''}
            onChange={(value) => set({ password: value || null })}
          />
        </FieldGrid>
        {proxies.length > 0 && (
          <More title={t.proxy} isOpen={form.proxy !== ''}>
            <SelectField
              label={t.proxyChoice}
              value={form.proxy}
              onChange={(value) => set({ proxy: value })}
              options={[
                { value: '', label: t.direct },
                { value: 'auto', label: t.auto },
                ...proxies.map((proxy) => ({ value: String(proxy.id), label: proxy.label })),
              ]}
            />
            {form.proxy !== '' && <Switch label={t.fallback} isOn={form.direct_fallback} onChange={(isOn) => set({ direct_fallback: isOn })} />}
          </More>
        )}
      </fieldset>
    </div>
  )
}
