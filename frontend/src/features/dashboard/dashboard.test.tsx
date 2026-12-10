import { renderToString } from 'react-dom/server'
import { expect, test } from 'vitest'
import { LeaveFigures } from './HomePage.tsx'
import { describe, statusOn, stitches, todayChip } from './availability.ts'
import { Loom } from './Loom.tsx'
import { ByDepartment, OrgChart } from './OrganizationSection.tsx'
import type { OrgPerson, Period } from './types.ts'

const TODAY = '2030-03-04'
const person = (over: Partial<OrgPerson>): OrgPerson => ({
  id: 'p1',
  first_name: 'Fatima',
  last_name: 'Ouazzani',
  job_title: 'Cheffe de projet',
  department: 'Opérations',
  status: 'present',
  periods: [],
  manager_id: null,
  manager: null,
  active: true,
  ...over,
})
const away: Period = { start_date: '2030-03-04', end_date: '2030-03-06', status: 'absent', leave_type: null }
const pending: Period = { start_date: '2030-03-05', end_date: '2030-03-08', status: 'pending', leave_type: 'Congé annuel' }

test('the loom marks away days, striped pending days, and an absence outranks a pending request', () => {
  const marks = stitches([pending, away], ['2030-03-04', '2030-03-05', '2030-03-07', '2030-03-09'])
  expect([...marks]).toEqual([
    ['2030-03-05', 'absent'],
    ['2030-03-07', 'pending'],
    ['2030-03-04', 'absent'],
  ])
})

test('each loom row has a sentence for screen readers, never a leave type for colleagues', () => {
  expect(describe('Karim', [away])).toMatch(/^Karim, absent du .*4.* au .*6/)
  expect(describe('Karim', [])).toBe('Karim, présent sur toute la période')
  const html = renderToString(
    <Loom
      days={['2030-03-04', '2030-03-05']}
      threads={[{ id: 'k', name: 'Karim B', role: 'Comptable', initials: 'KB', periods: [away] }]}
      isRest={() => false}
      today={TODAY}
    />,
  )
  expect(html).toContain('cell cell--absent')
  expect(html).toContain('loom__day--today')
  expect(html).not.toContain('Congé')
})

test('today is absent only for an approved absence; pending counts when asked', () => {
  expect(statusOn([away], TODAY)).toBe('absent')
  expect(statusOn([pending], '2030-03-05')).toBe('present')
  expect(statusOn([pending], '2030-03-05', true)).toBe('pending')
})

test('the organization chip says until when someone is away, without a type for Admin', () => {
  expect(todayChip(person({ periods: [away] }), TODAY)).toEqual({ kind: 'absent', text: expect.stringMatching(/^Absent jusqu’au/) })
  expect(todayChip(person({ periods: [{ ...away, leave_type: 'Congé maladie' }] }), TODAY).text).toMatch(/^Congé maladie jusqu’au/)
  expect(todayChip(person({ periods: [pending] }), TODAY)).toMatchObject({ kind: 'pending' })
  expect(todayChip(person({}), TODAY)).toEqual({ kind: 'present', text: 'Présent aujourd’hui' })
  expect(todayChip(person({ active: false }), TODAY).kind).toBe('deactivated')
})

test('people are grouped by department with a count', () => {
  const html = renderToString(
    <ByDepartment
      people={[person({ id: 'a' }), person({ id: 'b', first_name: 'Salma', department: 'Finance' })]}
      today={TODAY}
    />,
  )
  expect(html.indexOf('Opérations')).toBeLessThan(html.indexOf('Finance'))
  expect(html.replace(/<!-- -->/g, '')).toContain('1 personne')
})

test('the reporting tree nests reports under their manager, from the top down', () => {
  const html = renderToString(
    <OrgChart
      people={[
        person({ id: 'boss', first_name: 'Youssef' }),
        person({ id: 'mgr', first_name: 'Rachid', manager_id: 'boss' }),
        person({ id: 'emp', first_name: 'Mehdi', manager_id: 'mgr' }),
      ]}
      today={TODAY}
    />,
  )
  expect(html.match(/<ul class="tree/g)).toHaveLength(3)
  expect(html.indexOf('Youssef')).toBeLessThan(html.indexOf('Rachid'))
  expect(html.indexOf('Rachid')).toBeLessThan(html.indexOf('Mehdi'))
})

test('the leave card shows annual leave left as the hero number', () => {
  const html = renderToString(
    <LeaveFigures
      balances={[
        {
          leave_type_id: 't1',
          leave_type: 'Congé annuel',
          uses_balance: true,
          carried_over: 2,
          reserved_later: 0,
          opening: 18,
          accrued: 4,
          adjustments: 0,
          approved: 7,
          pending: 2.5,
          available: 12.5,
          entries: [],
        },
      ]}
    />,
  )
  expect(html).toContain('12,5')
  expect(html).toContain('jours restants de')
  expect(html).toContain('24')
})
