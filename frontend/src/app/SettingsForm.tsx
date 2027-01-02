import { Check, Undo2 } from 'lucide-react'
import { Fragment, useState, type ReactNode } from 'react'

import { ApiError } from '@/api/client'
import { useSaveSettings, useSettings, useStatus } from '@/api/queries'
import type { Settings, SettingsParts } from '@/api/types'
import { defineTexts } from '@/i18n'
import { Button, QueryState, useToast } from '@/ui'

import css from './SettingsForm.module.css'

const useTexts = defineTexts(
  {
    changed: 'Есть несохранённые изменения',
    save: 'Сохранить',
    reset: 'Вернуть как было',
    saved: 'Сохранено, бот уже работает по-новому',
    savedStopped: 'Сохранено, подействует после запуска',
    wrong: 'Не сохранено: проверь отмеченные поля',
  },
  {
    changed: 'You have unsaved changes',
    save: 'Save',
    reset: 'Undo',
    saved: 'Saved, the bot already works the new way',
    savedStopped: 'Saved, it will take effect when you start the bot',
    wrong: 'Not saved: check the marked fields',
  },
)

export interface FormTools<Form> {
  form: Form
  set: <Name extends keyof Form>(name: Name) => (value: Form[Name] | null) => void // null — поле пустое, сервер скажет, можно ли так
  errors: Partial<Record<keyof Form, string>>
  settings: Settings
}

interface SettingsFormProps<Part extends keyof SettingsParts> {
  part: Part
  children: (tools: FormTools<SettingsParts[Part]>) => ReactNode
}

/** Правки, которые ещё не сохранили. Лежат вне формы: можно уйти на другую страницу и вернуться, они дождутся. */
const unsaved: { [Part in keyof SettingsParts]?: Partial<SettingsParts[Part]> } = {}

/** Форма одной части настроек. Кнопка «Сохранить» появляется, только когда есть что сохранять. */
export function SettingsForm<Part extends keyof SettingsParts>({ part, children }: SettingsFormProps<Part>) {
  const settings = useSettings()
  return <QueryState query={settings}>{(loaded) => <Form part={part} settings={loaded} children={children} />}</QueryState>
}

function Form<Part extends keyof SettingsParts>({ part, settings, children }: SettingsFormProps<Part> & { settings: Settings }) {
  type Values = SettingsParts[Part]
  const t = useTexts()
  const toast = useToast()
  const isOn = useStatus().data?.is_on
  const save = useSaveSettings(part)
  const saved = settings[part]
  const [edits, setEdits] = useState<Partial<Values>>(unsaved[part] ?? {}) // только правки: остальное меняют и выключатели рядом, и сам бот
  const [errors, setErrors] = useState<FormTools<Values>['errors']>({})
  const [resets, setResets] = useState(0)
  const form: Values = { ...saved, ...edits }
  const isChanged = JSON.stringify(form) !== JSON.stringify(saved)

  const keep = (next: Partial<Values>) => {
    unsaved[part] = next
    setEdits(next)
  }
  const set: FormTools<Values>['set'] = (name) => (value) => {
    keep({ ...unsaved[part], [name]: value } as Partial<Values>)
    setErrors((old) => ({ ...old, [name]: undefined })) // поле поправили, прежняя ошибка уже не про него
  }
  const submit = async () => {
    const sent = edits
    try {
      await save.mutateAsync(form)
      const left = Object.entries(unsaved[part] ?? {}).filter(([name, value]) => value !== sent[name as keyof Values]) // это поправили, пока ждали ответ
      keep(Object.fromEntries(left) as Partial<Values>)
      setErrors({})
      toast.show(isOn ? t.saved : t.savedStopped)
    } catch (error) {
      const fields = error instanceof ApiError ? error.fields : {}
      setErrors(fields as FormTools<Values>['errors'])
      toast.showError(Object.keys(fields).length ? new Error(t.wrong) : (error as Error))
    }
  }
  const reset = () => {
    keep({})
    setErrors({})
    setResets(resets + 1)
  }

  return (
    <form
      className={css.form}
      onSubmit={(event) => {
        event.preventDefault()
        submit()
      }}
    >
      {/* После «Вернуть как было» рисуем поля заново: в них мог остаться текст, который не удалось прочитать */}
      <Fragment key={resets}>{children({ form, set, errors, settings })}</Fragment>
      {isChanged && (
        <div className={css.bar} data-save-bar>
          <span>{t.changed}</span>
          <Button icon={Undo2} onClick={reset}>
            {t.reset}
          </Button>
          <Button look="main" icon={Check} type="submit" isBusy={save.isPending}>
            {t.save}
          </Button>
        </div>
      )}
    </form>
  )
}
