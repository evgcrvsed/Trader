import { defineTexts } from '@/i18n'
import { useConfirm } from '@/ui'

const useTexts = defineTexts(
  {
    title: 'Включить карточки?',
    text:
      'Steam запрещает ботов и накрутку часов. За это он вправе без предупреждения заблокировать аккаунт вместе с играми и балансом. ' +
      'О таких случаях с обычными аккаунтами не известно, но риск есть.\n\n' +
      'Сами игры бот не скачивает и не запускает. Захочешь поиграть, он уступит и продолжит потом.',
    turnOn: 'Включить',
  },
  {
    title: 'Turn the cards on?',
    text:
      'Steam forbids bots and faked playtime. It may block an account for that without a warning, along with its games and balance. ' +
      'No such cases with ordinary accounts are known, but the risk is there.\n\n' +
      'The bot does not install or start the games themselves. When you want to play, it steps aside and goes on later.',
    turnOn: 'Turn on',
  },
)

/** Перед включением говорим, чем рискует аккаунт. Выключить можно без вопросов. */
export function useCardsQuestion() {
  const t = useTexts()
  const confirm = useConfirm()
  return async (isOn: boolean) => !isOn || confirm({ title: t.title, text: t.text, confirm: t.turnOn })
}
