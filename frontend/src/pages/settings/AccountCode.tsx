import { Copy } from 'lucide-react'

import { useGuardCode } from '@/api/queries'
import { useNow } from '@/app/useNow'
import { defineTexts } from '@/i18n'
import { Button, useToast } from '@/ui'

import css from './AccountPage.module.css'

const useTexts = defineTexts(
  { title: 'Код Steam Guard', copy: 'Скопировать код', copied: 'Код скопирован', left: (seconds: number) => `ещё ${seconds} сек` },
  { title: 'Steam Guard code', copy: 'Copy the code', copied: 'The code is copied', left: (seconds: number) => `${seconds} s left` },
)

/** Код для входа именно в этот аккаунт. На главной он есть только у того, который торгует. */
export function AccountCode({ account }: { account: number }) {
  const t = useTexts()
  const toast = useToast()
  const code = useGuardCode(account).data
  const now = useNow()
  if (!code) return null
  const left = Math.max(0, Math.ceil((code.until - now) / 1000))

  const copy = async () => {
    await navigator.clipboard.writeText(code.code)
    toast.show(t.copied)
  }

  return (
    <p className={css.code}>
      {t.title}
      <Button size="small" icon={Copy} title={t.copy} disabled={left === 0} onClick={copy}>
        {code.code}
      </Button>
      <small>{t.left(left)}</small>
    </p>
  )
}
