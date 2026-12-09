import { formatDate, t } from '../../shared/i18n.ts'
import type { LeaveRequest } from './types.ts'

/** "mar. 22 déc. → jeu. 24 déc., retour à midi" */
export function datesText(r: Pick<LeaveRequest, 'start_date' | 'end_date' | 'start_half' | 'end_half'>): string {
  const start = formatDate(r.start_date) + (r.start_half ? ` (${t('dates.afternoon')})` : '')
  const end = formatDate(r.end_date) + (r.end_half ? ` (${t('dates.noon')})` : '')
  return r.start_date === r.end_date && !r.start_half && !r.end_half ? start : `${start} → ${end}`
}
