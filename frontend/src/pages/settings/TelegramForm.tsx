import { useQueryClient } from '@tanstack/react-query'
import { ExternalLink, Send } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { request } from '@/api/client'
import { defineTexts } from '@/i18n'
import { Button, LinkButton, Note, PasswordField, TextField, useToast } from '@/ui'

import css from './TelegramForm.module.css'
import { useSubmit } from './useSubmit'

const useTexts = defineTexts(
  {
    create: 'Создай бота для сообщений',
    createText: 'Отправь @BotFather команду /newbot, придумай боту имя и адрес, который кончается на bot. В ответ придёт токен: длинная строка с двоеточием внутри',
    openFather: 'Открыть @BotFather',
    token: 'Токен',
    tokenHint: 'Он хранится зашифрованным',
    tokenKept: 'Сохранён. Впиши новый, только если сменился бот',
    write: 'Напиши своему боту',
    writeText: 'Ссылка на него есть в том же ответе. Отправь любое сообщение: первым бот написать не может. Если нужен общий чат, добавь бота туда',
    number: 'Узнай номер чата',
    numberText: 'Чтобы сообщения приходили лично тебе, напиши @userinfobot: в ответ придёт твой номер, строка Id',
    openInfo: 'Открыть @userinfobot',
    chat: 'Номер чата',
    chatHint: 'Номер группы начинается с минуса: добавь в неё @getidsbot, он его пришлёт. У открытого канала подойдёт и @имя',
    save: 'Сохранить и прислать пробное',
    saveHint: 'Сохранится, только если сообщение дойдёт',
    refused: 'Не сохранено',
    cancel: 'Отмена',
    sent: 'Пробное сообщение отправлено, загляни в Telegram',
  },
  {
    create: 'Create a bot for messages',
    createText: 'Send @BotFather the command /newbot, think of a name and an address that ends in bot. It will answer with a token: a long line with a colon inside',
    openFather: 'Open @BotFather',
    token: 'Token',
    tokenHint: 'It is stored encrypted',
    tokenKept: 'Saved. Enter a new one only if the bot has changed',
    write: 'Write to your bot',
    writeText: 'The link to it is in the same answer. Send it any message: a bot cannot write first. If you want a group chat, add the bot there',
    number: 'Find out the chat ID',
    numberText: 'To get the messages yourself, write to @userinfobot: it will answer with your number, the Id line',
    openInfo: 'Open @userinfobot',
    chat: 'Chat ID',
    chatHint: 'A group ID starts with a minus: add @getidsbot to the group and it will tell you. For a public channel @name works too',
    save: 'Save and send a test message',
    saveHint: 'Saved only if the message arrives',
    refused: 'Not saved',
    cancel: 'Cancel',
    sent: 'The test message is sent, have a look in Telegram',
  },
)

/** Сохраняет, куда писать. Кабинет сам шлёт туда пробное сообщение, и если оно не дошло, ничего не меняет. */
export function useTelegramSave(onSaved?: () => void) {
  const t = useTexts()
  const toast = useToast()
  const client = useQueryClient()
  return useSubmit(
    (form: { token: string; chat_id: string }) => request<{ chat_id: string | null }>('PUT', '/telegram', form),
    (saved) => {
      client.setQueryData(['telegram'], saved)
      toast.show(t.sent)
      onSaved?.()
    },
  )
}

function Step({ title, text, children }: { title: string; text: string; children?: ReactNode }) {
  return (
    <li>
      <h3>{title}</h3>
      <p>{text}</p>
      {children}
    </li>
  )
}

function BotLink({ name, label }: { name: string; label: string }) {
  return (
    <LinkButton to={`https://t.me/${name}`} target="_blank" rel="noreferrer" size="small" icon={ExternalLink}>
      {label}
    </LinkButton>
  )
}

interface TelegramFormProps {
  chatId: string | null // уже подключённый чат: тогда токен можно не вписывать
  onClose?: () => void
}

/** Подключение Telegram по шагам. Каждое поле стоит там, где только что узнали, что в него вписать. */
export function TelegramForm({ chatId, onClose }: TelegramFormProps) {
  const t = useTexts()
  const [token, setToken] = useState('')
  const [chat, setChat] = useState(chatId ?? '')
  const { submit, isBusy, refusal } = useTelegramSave(onClose)

  return (
    <form
      className={css.form}
      onSubmit={(event) => {
        event.preventDefault()
        submit({ token, chat_id: chat })
      }}
    >
      <ol className={css.steps}>
        <Step title={t.create} text={t.createText}>
          <BotLink name="BotFather" label={t.openFather} />
          <PasswordField label={t.token} hint={chatId ? t.tokenKept : t.tokenHint} autoComplete="new-password" value={token} onChange={setToken} />
        </Step>
        <Step title={t.write} text={t.writeText} />
        <Step title={t.number} text={t.numberText}>
          <BotLink name="userinfobot" label={t.openInfo} />
          <TextField label={t.chat} hint={t.chatHint} autoCapitalize="none" spellCheck={false} value={chat} onChange={setChat} />
        </Step>
      </ol>
      {refusal && (
        <Note tone="bad" title={t.refused}>
          {refusal}
        </Note>
      )}
      <div className={css.submit}>
        <p>{t.saveHint}</p>
        <Button look="main" type="submit" icon={Send} isBusy={isBusy} disabled={!chat || (!token && !chatId)}>
          {t.save}
        </Button>
        {onClose && <Button onClick={onClose}>{t.cancel}</Button>}
      </div>
    </form>
  )
}
