import { weekday } from '../../shared/calendar.ts'
import { addDays, isoDate } from '../../shared/dates.ts'
import type { Period, Range } from '../dashboard/types.ts'
import type { LeaveRequest } from '../leave/types.ts'

export type View = 'month' | 'week'

/** The whole month, or the week from Monday to Sunday, that contains the day. */
export function rangeOf(view: View, day: string): Range {
  const [y, m] = day.split('-').map(Number)
  if (view === 'month') return { start: isoDate(new Date(y, m - 1, 1)), end: isoDate(new Date(y, m, 0)) }
  const monday = addDays(day, 1 - weekday(day))
  return { start: monday, end: addDays(monday, 6) }
}

/** The same view some months or weeks away. */
export function move(view: View, day: string, by: number): string {
  if (view === 'week') return addDays(day, 7 * by)
  const [y, m] = day.split('-').map(Number)
  return isoDate(new Date(y, m - 1 + by, 1))
}

/** My own requests, as the calendar shows everyone's. */
export function ownPeriods(requests: LeaveRequest[], range: Range): Period[] {
  return requests
    .filter((r) => r.status === 'APPROVED' || r.status === 'SUBMITTED')
    .filter((r) => r.start_date <= range.end && r.end_date >= range.start)
    .map((r) => ({
      start_date: r.start_date,
      end_date: r.end_date,
      status: r.status === 'APPROVED' ? 'absent' : 'pending',
      leave_type: r.leave_type,
    }))
}
