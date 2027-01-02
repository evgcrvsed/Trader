import { useState } from 'react'

import { ApiError, request } from '@/api/client'
import type { Account, AccountForm } from '@/api/types'

import type { Transfer } from './steamFile'

const EMPTY: AccountForm = { login: '', password: null, shared_secret: null, identity_secret: null, steam_id: '', proxy: '', direct_fallback: false }

const read = ({ login, steam_id, proxy, direct_fallback }: Account): AccountForm => ({ ...EMPTY, login, steam_id, proxy, direct_fallback })

export type AccountErrors = Partial<Record<keyof AccountForm, string>>

/** Данные для входа: новый аккаунт или правка уже добавленного. Пустой пароль или ключ у добавленного значит «оставить прежний». */
export function useAccountForm(saved?: Account) {
  const [account, setAccount] = useState(saved)
  const [form, setForm] = useState(saved ? read(saved) : EMPTY)
  const [errors, setErrors] = useState<AccountErrors>({})

  const set = (changes: Partial<AccountForm>) => {
    setForm((old) => ({ ...old, ...changes }))
    setErrors((old) => ({ ...old, ...Object.fromEntries(Object.keys(changes).map((name) => [name, undefined])) })) // прежние ошибки уже не про то, что в этих полях
  }

  /** Добавляет или правит аккаунт и сразу проверяет вход: только так видно, что всё введено верно. */
  const enter = async (keep: () => Promise<Account>) => {
    setErrors({})
    try {
      const kept = await keep()
      setAccount(kept)
      setForm(read(kept))
      return await request<Account>('POST', `/accounts/${kept.id}/login`)
    } catch (error) {
      if (error instanceof ApiError) setErrors(error.fields)
      throw error
    }
  }

  const save = () => enter(() => (account ? request('PUT', `/accounts/${account.id}`, form) : request('POST', '/accounts', form)))
  const transfer = (file: Transfer) =>
    enter(async () => {
      await request('POST', '/accounts/import', file.content)
      const all = await request<Account[]>('GET', '/accounts')
      return all.find(({ login }) => login === file.login)!
    })

  return { form, set, errors, save, transfer, account }
}
