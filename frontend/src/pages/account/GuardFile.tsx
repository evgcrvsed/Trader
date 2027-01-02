import { CircleCheck, FileKey, FileUp, TriangleAlert } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { defineTexts } from '@/i18n'

import css from './GuardFile.module.css'
import { readSteamFile, type GuardKeys, type Transfer } from './steamFile'

const useTexts = defineTexts(
  {
    drop: 'Перетащи сюда файл .maFile',
    choose: 'или нажми и выбери его',
    chooseAny: 'или нажми и выбери его. Если бот переезжает с другого компьютера, подойдёт и файл переноса',
    other: 'Выбрать другой файл',
    encrypted: 'Этот файл зашифрован. Открой Steam Desktop Authenticator, нажми Manage Encryption, убери пароль и выбери файл снова',
    unknown: 'Это не похоже на файл Steam Guard. Нужен файл с окончанием .maFile',
    transfer: 'Это файл переноса. Он нужен, когда добавляешь аккаунт на новом месте, а тут подойдёт только файл .maFile',
  },
  {
    drop: 'Drop your .maFile here',
    choose: 'or click and choose it',
    chooseAny: 'or click and choose it. If the bot is moving from another computer, its transfer file fits too',
    other: 'Choose another file',
    encrypted: 'This file is encrypted. Open Steam Desktop Authenticator, press Manage Encryption, remove the password and choose the file again',
    unknown: 'This does not look like a Steam Guard file. It should end with .maFile',
    transfer: 'This is a transfer file. It is for adding the account in a new place, here only the .maFile fits',
  },
)

interface GuardFileProps {
  onKeys: (keys: GuardKeys) => void
  onTransfer?: (file: Transfer) => void // нет — файл переноса тут не нужен
  done?: ReactNode // что взяли из файла, если он уже есть
  doubt?: string // что в нём не так
}

/** Место для файла Steam Guard: перетащить или выбрать. */
export function GuardFile({ onKeys, onTransfer, done, doubt }: GuardFileProps) {
  const t = useTexts()
  const [error, setError] = useState('')
  const [isOver, setIsOver] = useState(false)

  const read = async (file: File | undefined) => {
    if (!file) return
    const found = readSteamFile(await file.text())
    setError('')
    if (found.kind === 'guard') onKeys(found)
    else if (found.kind === 'transfer' && onTransfer) onTransfer(found)
    else setError(t[found.kind])
  }

  const Icon = doubt ? TriangleAlert : done ? CircleCheck : isOver ? FileUp : FileKey
  return (
    <div>
      <label
        className={`${css.zone} ${isOver ? css.over : ''} ${doubt ? css.doubt : done ? css.done : ''} ${error ? css.wrong : ''}`}
        onDragOver={(event) => {
          event.preventDefault()
          setIsOver(true)
        }}
        onDragLeave={() => setIsOver(false)}
        onDrop={(event) => {
          event.preventDefault()
          setIsOver(false)
          read(event.dataTransfer.files[0])
        }}
      >
        <input
          type="file"
          onChange={(event) => {
            read(event.target.files?.[0])
            event.target.value = '' // чтобы тот же файл можно было выбрать ещё раз
          }}
        />
        <Icon size={28} strokeWidth={1.7} />
        <span>
          <strong>{done ?? t.drop}</strong>
          <small>{done ? t.other : onTransfer ? t.chooseAny : t.choose}</small>
        </span>
      </label>
      {(error || doubt) && (
        <p className={error ? css.error : css.warning} role="alert">
          {error || doubt}
        </p>
      )}
    </div>
  )
}
