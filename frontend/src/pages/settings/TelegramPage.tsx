import { useQueryClient } from '@tanstack/react-query'
import { Pencil, Send, Unplug } from 'lucide-react'
import { useState } from 'react'

import { request } from '@/api/client'
import { useAction, useTelegram } from '@/api/queries'
import { defineTexts, en, ru } from '@/i18n'
import { Button, Card, Note, QueryState, useConfirm, useToast } from '@/ui'

import { SettingsFrame } from './SettingsFrame'
import { TelegramForm, useTelegramSave } from './TelegramForm'
import css from './TelegramPage.module.css'

const useTexts = defineTexts(
  {
    title: 'Сообщения в Telegram',
    hint: 'Бот сам напишет о важном: продажи и покупки, находки, запуск, остановка и сбои. Всё остальное есть в журнале',
    sample: 'Так это выглядит',
    sampleName: 'Твой бот',
    sampleLines: [
      `14:05 Dual Berettas | Retribution: продан, получили ${ru.money(9640)}. Купили за ${ru.money(7810)}, заработали ${ru.money(1830)}`,
      `16:22 Secretly Serviced Sniper Rifle: куплен за ${ru.money(924)}`,
      '19:40 Торговля остановлена',
    ],
    connected: 'Telegram подключён',
    writes: (chat: string) => `Бот пишет в чат ${chat}: продажи и покупки, находки, запуск, остановка и сбои`,
    test: 'Прислать пробное',
    testFailed: 'Пробное сообщение не дошло',
    edit: 'Изменить',
    off: 'Отключить',
    offTitle: 'Отключить Telegram?',
    offText: 'Бот перестанет писать о продажах, покупках и сбоях. Токен и номер чата он забудет: чтобы подключить снова, их придётся вписать ещё раз.',
    offDone: 'Бот больше не пишет в Telegram',
  },
  {
    title: 'Messages in Telegram',
    hint: 'The bot writes to you about what matters: sales and purchases, finds, starts, stops and failures. Everything else is in the log',
    sample: 'This is how it looks',
    sampleName: 'Your bot',
    sampleLines: [
      `14:05 Dual Berettas | Retribution: sold, got ${en.money(9640)}. Bought for ${en.money(7810)}, earned ${en.money(1830)}`,
      `16:22 Secretly Serviced Sniper Rifle: bought for ${en.money(924)}`,
      '19:40 Trading stopped',
    ],
    connected: 'Telegram is connected',
    writes: (chat: string) => `The bot writes to the chat ${chat}: sales and purchases, finds, starts, stops and failures`,
    test: 'Send a test message',
    testFailed: 'The test message did not arrive',
    edit: 'Change',
    off: 'Disconnect',
    offTitle: 'Disconnect Telegram?',
    offText: 'The bot will stop writing about sales, purchases and failures. It will forget the token and the chat ID: to connect again you will have to enter them once more.',
    offDone: 'The bot no longer writes to Telegram',
  },
)

function Sample() {
  const t = useTexts()
  return (
    <aside className={css.sample}>
      <p>{t.sample}</p>
      <div className={css.bubble}>
        <strong>{t.sampleName}</strong>
        {t.sampleLines.map((line) => (
          <span key={line}>{line}</span>
        ))}
      </div>
    </aside>
  )
}

function Connected({ chatId, onEdit }: { chatId: string; onEdit: () => void }) {
  const t = useTexts()
  const toast = useToast()
  const confirm = useConfirm()
  const client = useQueryClient()
  const test = useTelegramSave()
  const disconnect = useAction(() => request('DELETE', '/telegram'), {
    onSuccess: (answer) => {
      client.setQueryData(['telegram'], answer)
      toast.show(t.offDone)
    },
  })

  return (
    <Card title={t.connected} hint={t.writes(chatId)} icon={Send}>
      {test.refusal && (
        <Note tone="bad" title={t.testFailed}>
          {test.refusal}
        </Note>
      )}
      <div className={css.buttons}>
        <Button icon={Send} isBusy={test.isBusy} onClick={() => test.submit({ token: '', chat_id: chatId })}>
          {t.test}
        </Button>
        <Button icon={Pencil} onClick={onEdit}>
          {t.edit}
        </Button>
        <Button
          look="danger"
          icon={Unplug}
          isBusy={disconnect.isPending}
          onClick={async () => (await confirm({ title: t.offTitle, text: t.offText, confirm: t.off, isDanger: true })) && disconnect.mutate()}
        >
          {t.off}
        </Button>
      </div>
    </Card>
  )
}

/** Telegram: подключить по шагам, проверить, отключить. */
export function TelegramPage() {
  const t = useTexts()
  const telegram = useTelegram()
  const [isEditing, setIsEditing] = useState(false)
  return (
    <SettingsFrame>
      <QueryState query={telegram}>
        {({ chat_id: chatId }) =>
          chatId && !isEditing ? (
            <Connected chatId={chatId} onEdit={() => setIsEditing(true)} />
          ) : (
            <Card title={t.title} hint={t.hint} icon={Send}>
              <div className={css.columns}>
                <TelegramForm chatId={chatId} onClose={chatId ? () => setIsEditing(false) : undefined} />
                <Sample />
              </div>
            </Card>
          )
        }
      </QueryState>
    </SettingsFrame>
  )
}
