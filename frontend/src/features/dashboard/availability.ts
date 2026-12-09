import { formatDate, t } from '../../shared/i18n.ts'
import type { OrgPerson, Period } from './types.ts'

/** What one day of one person looks like: away, pending (striped) or nothing to show. */
export type Stitch = 'absent' | 'pending'

/** Day → stitch for a list of periods; an absence outranks a pending request on the same day. */
export function stitches(periods: Period[], days: string[]): Map<string, Stitch> {
  const out = new Map<string, Stitch>()
  for (const p of periods)
    for (const d of days)
      if (d >= p.start_date && d <= p.end_date && out.get(d) !== 'absent')
        out.set(d, p.status === 'absent' ? 'absent' : 'pending')
  return out
}

/** A sentence per person for screen readers, e.g. "Karim, absent du 15 déc. au 18 déc." */
export function describe(name: string, periods: Period[]): string {
  if (periods.length === 0) return `${name}, ${t('loom.presentAll')}`
  return `${name}, ${periods
    .map(
      (p) =>
        `${p.status === 'absent' ? t('loom.away') : t('loom.pending')} ${
          p.start_date === p.end_date
            ? `${t('loom.on')} ${formatDate(p.start_date)}`
            : `${t('loom.from')} ${formatDate(p.start_date)} ${t('loom.to')} ${formatDate(p.end_date)}`
        }`,
    )
    .join(', ')}`
}

/** The availability on a given day: absent beats pending beats present. */
export function statusOn(periods: Period[], day: string, withPending = false): 'present' | 'absent' | 'pending' {
  const today = periods.filter((p) => day >= p.start_date && day <= p.end_date)
  if (today.some((p) => p.status === 'absent')) return 'absent'
  if (withPending && today.length > 0) return 'pending'
  return 'present'
}

export type OrgFilters = { department_id: string; manager_id: string; include_deactivated: boolean; q: string }
export const NO_FILTERS: OrgFilters = { department_id: '', manager_id: '', include_deactivated: false, q: '' }

/** The chip for today: away until when, a pending request (HR only), or in. */
export function todayChip(p: OrgPerson, today: string): { kind: string; text: string } {
  if (!p.active) return { kind: 'deactivated', text: t('home.deactivated') }
  const now = statusOn(p.periods, today)
  if (now === 'absent') {
    const period = p.periods.find((x) => x.status === 'absent' && today >= x.start_date && today <= x.end_date)!
    const what = period.leave_type ?? t('availability.absent')
    const until =
      period.end_date === today ? t('home.today').toLowerCase() : `${t('home.until')} ${formatDate(period.end_date)}`
    return { kind: 'absent', text: `${what} ${until}` }
  }
  const pending = p.periods.find((x) => x.status === 'pending')
  if (pending) {
    const dates =
      pending.start_date === pending.end_date
        ? formatDate(pending.start_date)
        : `${formatDate(pending.start_date)} → ${formatDate(pending.end_date)}`
    return { kind: 'pending', text: `${pending.leave_type ?? ''} ${t('home.pendingShort')}, ${dates}`.trim() }
  }
  return { kind: 'present', text: t('home.inToday') }
}
