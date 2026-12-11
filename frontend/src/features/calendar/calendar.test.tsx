import { renderToString } from 'react-dom/server'
import { expect, test } from 'vitest'
import { errorMessage } from '../../shared/i18n.ts'
import { coverageLines } from '../leave/format.ts'
import { RegisterTable, type RegisterRow } from '../leave/RegisterPage.tsx'
import type { LeaveRequest } from '../leave/types.ts'
import { AbsenceList } from './CalendarPage.tsx'
import { move, ownPeriods, rangeOf } from './calendar.ts'

test('a month runs to its last day and a week from Monday to Sunday', () => {
  expect(rangeOf('month', '2028-02-10')).toEqual({ start: '2028-02-01', end: '2028-02-29' })
  expect(rangeOf('week', '2026-12-13')).toEqual({ start: '2026-12-07', end: '2026-12-13' }) // a Sunday
  expect(rangeOf('week', '2026-12-31')).toEqual({ start: '2026-12-28', end: '2027-01-03' })
})

test('moving by month never skips a short one', () => {
  expect(move('month', '2027-01-31', 1)).toBe('2027-02-01')
  expect(move('month', '2027-01-15', -1)).toBe('2026-12-01')
  expect(move('week', '2026-12-30', 1)).toBe('2027-01-06')
})

test('my calendar shows my submitted and approved leave only', () => {
  const request = (status: LeaveRequest['status'], day: string) =>
    ({ status, start_date: day, end_date: day, leave_type: 'Congé annuel' }) as LeaveRequest
  const periods = ownPeriods(
    [
      request('APPROVED', '2026-12-01'),
      request('SUBMITTED', '2026-12-31'),
      request('DRAFT', '2026-12-10'),
      request('CANCELLED', '2026-12-10'),
      request('APPROVED', '2027-01-01'),
    ],
    { start: '2026-12-01', end: '2026-12-31' },
  )
  expect(periods.map((p) => [p.start_date, p.status])).toEqual([
    ['2026-12-01', 'absent'],
    ['2026-12-31', 'pending'],
  ])
})

test('without a leave type from the API, the list only says absent', () => {
  const html = renderToString(
    <AbsenceList
      threads={[
        {
          id: 'a',
          name: 'Fatima Test',
          role: null,
          initials: 'FT',
          periods: [{ start_date: '2026-12-01', end_date: '2026-12-01', status: 'absent', leave_type: null }],
        },
      ]}
    />,
  )
  expect(html).toContain('Absent')
  expect(html).toContain('Approuvé')
})

test('days in a row with the same people absent become one line', () => {
  const lines = coverageLines([
    { day: '2030-03-05', absent: ['Fatima', 'Mehdi'] },
    { day: '2030-03-06', absent: ['Fatima', 'Mehdi'] },
    { day: '2030-03-07', absent: ['Fatima', 'Omar'] },
  ])
  expect(lines).toEqual(['5 mars 2030 → 6 mars 2030 : Fatima, Mehdi', '7 mars 2030 : Fatima, Omar'])
})

test('cancelled leave and short notice show in the register, not in the departure list', () => {
  const row: RegisterRow = {
    employee: 'Fatima Test',
    department: null,
    start_date: '2026-12-01',
    end_date: '2026-12-02',
    start_half: false,
    end_half: false,
    working_days: 2,
    approved_on: '2026-11-20',
    cancelled: false,
    short_notice: true,
  }
  const rows = [row, { ...row, employee: 'Mehdi Test', cancelled: true }]
  const list = renderToString(<RegisterTable rows={rows} full={false} />)
  expect(list).toContain('Fatima')
  expect(list).not.toContain('Mehdi')
  expect(list).not.toContain('Moins de 30 jours')
  const full = renderToString(<RegisterTable rows={rows} full />)
  expect(full).toContain('Annulé')
  expect(full).toContain('Moins de 30 jours')
  expect(renderToString(<RegisterTable rows={[]} full />)).toContain('Aucun congé annuel')
})

test('delegation errors have a French message', () => {
  for (const code of ['delegation_overlap', 'invalid_delegate', 'invalid_delegation_dates', 'delegation_not_found'])
    expect(errorMessage(code)).not.toBe(errorMessage('unknown'))
})
