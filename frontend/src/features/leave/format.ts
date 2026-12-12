import { days, formatDate, t } from '../../shared/i18n.ts'
import type { CoverageDay, LeaveRequest, LeaveType } from './types.ts'

/** "mar. 22 déc. → jeu. 24 déc., retour à midi" */
export function datesText(r: Pick<LeaveRequest, 'start_date' | 'end_date' | 'start_half' | 'end_half'>): string {
  const start = formatDate(r.start_date) + (r.start_half ? ` (${t('dates.afternoon')})` : '')
  const end = formatDate(r.end_date) + (r.end_half ? ` (${t('dates.noon')})` : '')
  return r.start_date === r.end_date && !r.start_half && !r.end_half ? start : `${start} → ${end}`
}

/** Days in a row with the same people absent, as one line: "5 mars 2030 → 6 mars 2030 : Fatima, Mehdi" */
export function coverageLines(coverage: CoverageDay[]): string[] {
  const groups: { start: string; end: string; who: string }[] = []
  for (const { day, absent } of coverage) {
    const who = absent.join(', ')
    const last = groups.at(-1)
    if (last?.who === who) last.end = day
    else groups.push({ start: day, end: day, who })
  }
  return groups.map(
    (g) => `${g.start === g.end ? formatDate(g.start) : `${formatDate(g.start)} → ${formatDate(g.end)}`} : ${g.who}`,
  )
}

/** "Justificatif demandé au-delà de 4 jours" (BR-LEAVE-09) */
export function documentRule(type: LeaveType): string {
  const above = type.document_above_days
  return above === null ? t('sheet.document') : `${t('sheet.document')} ${t('document.above')} ${days(above)}`
}
