import { useFormat } from '@/i18n'

const YEARLESS = 300 * 24 * 60 * 60_000 // пока число и месяц не могли повториться, год не нужен

/** Когда была сделка. История тянется годами, поэтому у старых сделок вместо времени год: «29 дек. 2024». */
export function useDealDate() {
  const format = useFormat()
  return (date: string) => (Date.now() - Date.parse(date) < YEARLESS ? format.moment(date) : `${format.date(date)} ${new Date(date).getFullYear()}`)
}
