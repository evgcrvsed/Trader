import { useQueryClient } from '@tanstack/react-query'
import { Check } from 'lucide-react'
import { useState } from 'react'

import { request } from '@/api/client'
import { useAccounts } from '@/api/queries'
import type { Proxies } from '@/api/types'
import { defineTexts } from '@/i18n'
import { Button, Card, TextArea, useConfirm, useToast } from '@/ui'

import css from './ProxyEditor.module.css'
import { useSubmit } from './useSubmit'

const useTexts = defineTexts(
  {
    title: 'Список прокси',
    label: 'По одному в строке',
    hint: 'Вид строки: host:port:логин:пароль. Можно и через пробелы. HTTP это или SOCKS5, бот поймёт сам при проверке',
    example: '45.130.10.5:8000:login:password',
    save: 'Сохранить список',
    cancel: 'Отмена',
    saved: 'Список сохранён',
    lostTitle: 'Бот пойдёт в Steam напрямую',
    lostText: (names: string) => `Без прокси останется: ${names}. Пока не выберешь другой прокси в настройках аккаунта, бот будет ходить в Steam с этого компьютера.`,
  },
  {
    title: 'Proxy list',
    label: 'One per line',
    hint: 'The format is host:port:login:password. Spaces work too. The bot finds out whether it is HTTP or SOCKS5 when it checks the proxy',
    example: '45.130.10.5:8000:login:password',
    save: 'Save the list',
    cancel: 'Cancel',
    saved: 'The list is saved',
    lostTitle: 'The bot will go to Steam directly',
    lostText: (names: string) => `Left without a proxy: ${names}. Until you choose another one in the account settings, the bot will go to Steam from this computer.`,
  },
)

/** Список прокси текстом. В нём пароли, поэтому сам он не показывается, только по кнопке. */
export function ProxyEditor({ saved, onClose }: { saved: Proxies; onClose: () => void }) {
  const t = useTexts()
  const toast = useToast()
  const confirm = useConfirm()
  const client = useQueryClient()
  const accounts = useAccounts().data ?? []
  const [text, setText] = useState(saved.text)

  const { submit, isBusy, refusal } = useSubmit(
    (next: string) => request<Proxies>('PUT', '/proxies', { text: next }),
    (answer) => {
      client.setQueryData(['proxies'], answer)
      client.invalidateQueries({ queryKey: ['accounts'] })
      toast.show(t.saved)
      onClose()
    },
  )

  /** Кого правка оставит без прокси. Бот узнаёт прокси по всей строке, поэтому и с новым паролем это уже другой прокси. */
  const findLost = () => {
    const lines = text.split('\n').map((line) => line.trim())
    const before = saved.text.split('\n')
    const removed = saved.proxies.filter((_, index) => !lines.includes(before[index] ?? '')).map((proxy) => String(proxy.id))
    return accounts.filter((account) => removed.includes(account.proxy)).map((account) => account.nickname || account.login)
  }

  const save = async () => {
    const lost = findLost()
    if (lost.length && !(await confirm({ title: t.lostTitle, text: t.lostText(lost.join(', ')), confirm: t.save, isDanger: true }))) return
    submit(text)
  }

  return (
    <Card title={t.title}>
      <form
        className={css.form}
        onSubmit={(event) => {
          event.preventDefault()
          save()
        }}
      >
        <TextArea label={t.label} hint={t.hint} error={refusal} placeholder={t.example} value={text} onChange={setText} wrap="off" autoComplete="off" autoCapitalize="none" autoFocus />
        <div className={css.buttons}>
          <Button look="main" type="submit" icon={Check} isBusy={isBusy}>
            {t.save}
          </Button>
          <Button onClick={onClose}>{t.cancel}</Button>
        </div>
      </form>
    </Card>
  )
}
