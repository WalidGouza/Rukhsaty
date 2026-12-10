import { useEffect, useState } from 'react'
import { api } from './api.ts'
import { addDays, isoDate } from './dates.ts'

/** Every calendar day from start to end (YYYY-MM-DD), both included. */
export function eachDay(start: string, end: string, max = 400): string[] {
  const out: string[] = []
  const [y, m, d] = start.split('-').map(Number)
  for (let i = 0; out.length < max; i++) {
    const iso = isoDate(new Date(y, m - 1, d + i))
    if (iso > end) break
    out.push(iso)
  }
  return out
}

/** ISO weekday: 1 = Monday … 7 = Sunday. */
export function weekday(iso: string): number {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d).getDay() || 7
}

const shortDay = new Intl.DateTimeFormat('fr-FR', { weekday: 'short' })
export function dayName(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  return shortDay.format(new Date(y, m - 1, d)).replace('.', '')
}

// One fetch per page load: rest days and holidays rarely change
let restDays: Promise<number[]> | null = null
const holidays = new Map<number, Promise<string[]>>()

/** After HR changes them, so the next screen loads them again. */
export function forgetCalendar() {
  restDays = null
  holidays.clear()
}

type Holiday = { date: string; days: number }

/** Every day off of a list of holidays, however many days each one lasts. */
export function daysOff(list: Holiday[]): string[] {
  return list.flatMap((h) => Array.from({ length: h.days }, (_, i) => addDays(h.date, i)))
}

/** Tells whether a day is a weekly rest day or a public holiday of the organization. */
export function useRestDays(start: string, end: string): (iso: string) => boolean {
  const [state, setState] = useState<{ rest: number[]; off: Set<string> }>({ rest: [6, 7], off: new Set() })
  const from = Number(start.slice(0, 4))
  const to = Number(end.slice(0, 4))
  useEffect(() => {
    if (!from || !to) return
    let live = true
    restDays ??= api<{ weekly_rest_days: number[] }>('/organization/rest-days').then(
      (r) => r.weekly_rest_days,
      () => [6, 7],
    )
    const years = Array.from({ length: Math.min(to - from + 1, 3) }, (_, i) => from + i)
    for (const year of years)
      if (!holidays.has(year))
        holidays.set(
          year,
          api<Holiday[]>(`/organization/holidays?year=${year}`).then(
            daysOff,
            () => [],
          ),
        )
    Promise.all([restDays, ...years.map((y) => holidays.get(y)!)]).then(([rest, ...offs]) => {
      if (live) setState({ rest, off: new Set(offs.flat()) })
    })
    return () => {
      live = false
    }
  }, [from, to])
  return (iso) => state.rest.includes(weekday(iso)) || state.off.has(iso)
}
