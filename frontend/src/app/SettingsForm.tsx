import { Check, Undo2 } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { ApiError } from '@/api/client'
import { useSaveSettings, useSettings } from '@/api/queries'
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
    wrong: 'Не сохранено: проверь отмеченные поля',
  },
  {
    changed: 'You have unsaved changes',
    save: 'Save',
    reset: 'Undo',
    saved: 'Saved, the bot already works the new way',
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

/** Форма одной части настроек. Кнопка «Сохранить» появляется, только когда есть что сохранять. */
export function SettingsForm<Part extends keyof SettingsParts>({ part, children }: SettingsFormProps<Part>) {
  const settings = useSettings()
  return <QueryState query={settings}>{(loaded) => <Form part={part} settings={loaded} children={children} />}</QueryState>
}

function Form<Part extends keyof SettingsParts>({ part, settings, children }: SettingsFormProps<Part> & { settings: Settings }) {
  type Values = SettingsParts[Part]
  const t = useTexts()
  const toast = useToast()
  const save = useSaveSettings(part)
  const saved = settings[part]
  const [edits, setEdits] = useState<Partial<Values>>({}) // только правки: остальное меняют и выключатели рядом, и сам бот
  const [errors, setErrors] = useState<FormTools<Values>['errors']>({})
  const form: Values = { ...saved, ...edits }
  const isChanged = JSON.stringify(form) !== JSON.stringify(saved)

  const submit = () =>
    save.mutate(form, {
      onSuccess: () => {
        setEdits({})
        setErrors({})
        toast.show(t.saved)
      },
      onError: (error) => {
        const fields = error instanceof ApiError ? error.fields : {}
        setErrors(fields as FormTools<Values>['errors'])
        toast.showError(Object.keys(fields).length ? new Error(t.wrong) : error)
      },
    })

  return (
    <form
      className={css.form}
      onSubmit={(event) => {
        event.preventDefault()
        submit()
      }}
    >
      {children({ form, set: (name) => (value) => setEdits((old) => ({ ...old, [name]: value })), errors, settings })}
      {isChanged && (
        <div className={css.bar} data-save-bar>
          <span>{t.changed}</span>
          <Button
            icon={Undo2}
            onClick={() => {
              setEdits({})
              setErrors({})
            }}
          >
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
