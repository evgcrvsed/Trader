import { useState } from 'react'

import { ApiError, request } from '@/api/client'
import type { Account, AccountForm } from '@/api/types'

const EMPTY: AccountForm = { login: '', password: null, shared_secret: null, identity_secret: null, steam_id: '', proxy: '', direct_fallback: false }

export type AccountErrors = Partial<Record<keyof AccountForm, string>>

/** Данные для входа: новый аккаунт или правка уже добавленного. Пустой пароль или ключ у добавленного значит «оставить прежний». */
export function useAccountForm(saved?: Account) {
  const [account, setAccount] = useState(saved)
  const [form, setForm] = useState<AccountForm>(
    saved ? { ...EMPTY, login: saved.login, steam_id: saved.steam_id, proxy: saved.proxy, direct_fallback: saved.direct_fallback } : EMPTY,
  )
  const [errors, setErrors] = useState<AccountErrors>({})
  const set = (changes: Partial<AccountForm>) => setForm((old) => ({ ...old, ...changes }))

  /** Сохраняет и сразу проверяет вход: только так видно, что всё введено верно. */
  const save = async () => {
    setErrors({})
    try {
      const kept = account ? await request<Account>('PUT', `/accounts/${account.id}`, form) : await request<Account>('POST', '/accounts', form)
      setAccount(kept)
      setForm((old) => ({ ...old, password: null, shared_secret: null, identity_secret: null }))
      return await request<Account>('POST', `/accounts/${kept.id}/login`)
    } catch (error) {
      if (error instanceof ApiError) setErrors(error.fields)
      throw error
    }
  }

  return { form, set, errors, save, account }
}
