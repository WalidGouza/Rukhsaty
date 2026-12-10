import { renderToString } from 'react-dom/server'
import { expect, test } from 'vitest'
import { daysOff } from '../../shared/calendar.ts'
import { errorMessage } from '../../shared/i18n.ts'
import HolidayRow from './HolidayRow.tsx'
import { WEEK, period, type Holiday } from './holidays.ts'

const fitr: Holiday = {
  id: '1',
  date: '2027-03-31',
  name: 'Aïd al-Fitr',
  days: 2,
  yearly: false,
  estimated: true,
  kind: 'religious',
}
const row = (over: Partial<Holiday>) =>
  renderToString(<HolidayRow holiday={{ ...fitr, ...over }} onEdit={() => {}} onRemove={() => {}} />)

test('a holiday shows its days, and an estimated date says so', () => {
  expect(period(fitr)).toBe('31 mars 2027 – 1 avr. 2027')
  expect(row({})).toContain('2 jours')
  expect(row({})).toContain('Date estimée')
  expect(row({ estimated: false })).not.toContain('Date estimée')
  expect(row({ days: 0 })).toContain('Non observé')
})

test('only a holiday the company added can be deleted', () => {
  expect(row({})).not.toContain('Supprimer')
  expect(row({ kind: null })).toContain('Supprimer')
})

test('the week starts on Monday, like the API', () => {
  expect([WEEK[0], WEEK[6]]).toEqual(['Lundi', 'Dimanche'])
})

test('settings errors from the API have their own French messages', () => {
  for (const code of ['holiday_exists', 'holiday_not_found', 'holiday_year', 'holiday_is_default', 'invalid_rest_days'])
    expect(errorMessage(code)).not.toBe(errorMessage('unknown'))
})

test('br_leave_01 a holiday of several days takes them all off, one of 0 days none', () => {
  expect(daysOff([fitr, { ...fitr, days: 0, date: '2027-05-17' }])).toEqual(['2027-03-31', '2027-04-01'])
})
