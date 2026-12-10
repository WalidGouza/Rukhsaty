import { addDays } from '../../shared/dates.ts'
import { formatDate } from '../../shared/i18n.ts'

export type Holiday = {
  id: string
  date: string
  name: string
  days: number
  yearly: boolean
  estimated: boolean
  /** A Moroccan holiday; null for one the company added */
  kind: 'fixed' | 'religious' | null
}

const weekday = new Intl.DateTimeFormat('fr-FR', { weekday: 'long' })
/** Monday first: position + 1 is the ISO weekday. 1 January 2024 was a Monday. */
export const WEEK = Array.from({ length: 7 }, (_, i) => {
  const name = weekday.format(new Date(2024, 0, i + 1))
  return name[0].toUpperCase() + name.slice(1)
})

export function period({ date, days }: Pick<Holiday, 'date' | 'days'>): string {
  return days > 1 ? `${formatDate(date)} – ${formatDate(addDays(date, days - 1))}` : formatDate(date)
}
