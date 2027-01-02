import { useMutation } from '@tanstack/react-query'

import { useToast } from '@/ui'

/** Отправка формы. Причину отказа показывает сама форма, рядом с полем. Всплывает только «кабинет не отвечает»: поля тут ни при чём. */
export function useSubmit<Form, Result>(send: (form: Form) => Promise<Result>, onSuccess: (result: Result) => unknown) {
  const toast = useToast()
  const { mutate, isPending, error } = useMutation<Result, Error, Form>({
    mutationFn: send,
    onSuccess,
    onError: (failure) => !failure.message && toast.showError(failure),
  })
  return { submit: mutate, isBusy: isPending, refusal: error?.message }
}
