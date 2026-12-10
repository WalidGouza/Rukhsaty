export type OldDays = {
  employee_id: string
  leave_type_id: string
  employee: string
  leave_type: string
  old_days: number
  carried_over: number
  carry_over_limit: number | null
}

/** The month before a date, as YYYY-MM. */
export function previousMonth(iso: string): string {
  const [year, month] = iso.split('-').map(Number)
  return month === 1 ? `${year - 1}-12` : `${year}-${String(month - 1).padStart(2, '0')}`
}
