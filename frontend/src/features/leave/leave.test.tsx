import { renderToString } from 'react-dom/server'
import { expect, test } from 'vitest'
import { days, formatDate } from '../../shared/i18n.ts'
import { InboxCard } from './ApprovalsPage.tsx'
import { Balances, Dates } from './LeavePage.tsx'
import type { Balance, LeaveRequest } from './types.ts'

const request: LeaveRequest = {
  id: 'r1',
  leave_type_id: 't1',
  leave_type: 'Congé annuel',
  start_date: '2030-03-04',
  end_date: '2030-03-08',
  start_half: true,
  end_half: false,
  working_days: 4.5,
  status: 'SUBMITTED',
  reason: 'Voyage',
  decision_comment: null,
}

const balance = (over: Partial<Balance>): Balance => ({
  leave_type_id: 't1',
  leave_type: 'Congé annuel',
  uses_balance: true,
  opening: 18,
  accrued: 0,
  adjustments: 0,
  approved: 3,
  pending: 2,
  available: 13,
  entries: [],
  ...over,
})

test('days are formatted in French, to the half day', () => {
  expect(days(1)).toBe('1 jour')
  expect(days(2.5)).toBe('2,5 jours')
})

test('API dates are shown as calendar dates, never shifted by the timezone', () => {
  expect(formatDate('2030-03-04')).toContain('4')
  expect(formatDate('2030-03-04')).toContain('2030')
})

test('a request shows its dates, half days and working days', () => {
  const html = renderToString(<Dates request={request} />)
  expect(html).toContain('(après-midi)')
  expect(html).toContain('4,5 jours')
})

test('balances show available days, and days taken for types without a balance', () => {
  const html = renderToString(
    <Balances
      balances={[balance({}), balance({ leave_type_id: 't2', leave_type: 'Sans solde', uses_balance: false, available: null })]}
    />,
  )
  expect(html).toContain('13 jours')
  expect(html).toContain('disponibles')
  expect(html).toContain('5 jours')
  expect(html).toContain('pris')
})

test('the approval card shows the balance after approval and who else is absent', () => {
  const html = renderToString(
    <InboxCard
      item={{
        request,
        employee: 'Fatima Zahra Ouazzani',
        department: 'Opérations',
        available_after_approval: 8.5,
        absent_colleagues: ['Mehdi Kettani'],
      }}
      act={async () => undefined}
    />,
  )
  for (const text of ['Fatima Zahra Ouazzani', 'Opérations', '8,5 jours', 'Mehdi Kettani', 'Approuver', 'Refuser']) {
    expect(html).toContain(text)
  }
})
