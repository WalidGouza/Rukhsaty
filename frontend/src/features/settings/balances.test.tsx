import { renderToString } from 'react-dom/server'
import { expect, test } from 'vitest'
import { errorMessage } from '../../shared/i18n.ts'
import { OldDaysList } from './BalancesCard.tsx'
import { previousMonth, type OldDays } from './balances.ts'

const row: OldDays = {
  employee_id: 'e',
  leave_type_id: 't',
  employee: 'Fatima Test',
  leave_type: 'Congé annuel',
  old_days: 6,
  carried_over: 18,
  carry_over_limit: null,
}

test('the month to accrue is the one before today, across years', () => {
  expect(previousMonth('2026-12-10')).toBe('2026-11')
  expect(previousMonth('2027-01-31')).toBe('2026-12')
})

test('the old days list says why each person is in it', () => {
  const old = renderToString(<OldDaysList rows={[row]} />)
  expect(old).toContain('6 jours acquis il y a deux ans ou plus')
  expect(old).not.toContain('limite')
  const above = renderToString(<OldDaysList rows={[{ ...row, old_days: 0, carry_over_limit: 5 }]} />)
  expect(above).toContain('18 jours reportés, pour une limite de 5 jours')
  expect(above).not.toContain('deux ans ou plus ·')
})

test('balance errors from the API have their own French messages', () => {
  for (const code of ['annual_type_exists', 'month_not_over', 'accrual_rate_not_half_day', 'leave_type_has_no_balance'])
    expect(errorMessage(code)).not.toBe(errorMessage('unknown'))
})
