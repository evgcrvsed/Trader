import { Copy, KeyRound, ShieldCheck } from 'lucide-react'

import { useGuardCode } from '@/api/queries'
import { useNow } from '@/app/useNow'
import { defineTexts } from '@/i18n'
import { Card, LinkButton, Progress, Skeleton, useToast } from '@/ui'

import css from './GuardCode.module.css'

const LIFETIME = 30_000

const useTexts = defineTexts(
  { title: 'Код Steam Guard', copied: 'Код скопирован', copy: 'Скопировать код', time: 'Сколько код ещё действует', confirmations: 'Подтверждения' },
  { title: 'Steam Guard code', copied: 'The code is copied', copy: 'Copy the code', time: 'How long the code still works', confirmations: 'Confirmations' },
)

/** Код для входа в Steam: нажал — скопировал. */
export function GuardCode({ account }: { account: number }) {
  const t = useTexts()
  const toast = useToast()
  const code = useGuardCode(account).data
  const now = useNow()
  const left = code ? Math.max(0, code.until - now) : 0

  const copy = async () => {
    await navigator.clipboard.writeText(code!.code)
    toast.show(t.copied)
  }

  return (
    <Card
      title={t.title}
      icon={KeyRound}
      actions={
        <LinkButton to="/settings/confirmations" size="small" icon={ShieldCheck}>
          {t.confirmations}
        </LinkButton>
      }
    >
      {code ? (
        <button type="button" className={css.code} title={t.copy} onClick={copy}>
          <strong>{code.code}</strong>
          <Copy size={18} />
          <span className={css.bar}>
            <Progress value={left} total={LIFETIME} label={t.time} color={left < 6000 ? 'var(--accent)' : 'var(--muted)'} />
          </span>
        </button>
      ) : (
        <Skeleton lines={2} />
      )}
    </Card>
  )
}
