import { renderToString } from 'react-dom/server'
import { expect, test } from 'vitest'
import { ByDepartment, OrgChart, PersonCard } from './HomePage.tsx'
import type { OrgPerson } from './types.ts'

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

test('a person card shows name, job title, department and status', () => {
  const html = renderToString(<PersonCard person={person({})} />)
  for (const text of ['Fatima', 'Ouazzani', 'Cheffe de projet', 'Opérations', 'Présent']) expect(html).toContain(text)
})

test('an absence without a leave type shows only that the person is away', () => {
  const html = renderToString(
    <PersonCard
      person={person({
        status: 'absent',
        periods: [{ start_date: '2030-03-04', end_date: '2030-03-06', status: 'absent', leave_type: null }],
      })}
    />,
  )
  expect(html).toContain('Absent')
  expect(html).not.toContain('Congé')
})

test('a manager sees leave types and available balances on their team cards', () => {
  const html = renderToString(
    <PersonCard
      person={person({
        status: 'pending',
        periods: [{ start_date: '2030-03-04', end_date: '2030-03-04', status: 'pending', leave_type: 'Congé annuel' }],
      })}
      balances={[{ leave_type: 'Congé annuel', available: 7.5 }]}
    />,
  )
  for (const text of ['En attente', 'Congé annuel', '7,5 jours']) expect(html).toContain(text)
})

test('the list groups people by department and marks deactivated accounts', () => {
  const html = renderToString(
    <ByDepartment
      people={[
        person({ id: 'a' }),
        person({ id: 'b', first_name: 'Salma', department: 'Finance' }),
        person({ id: 'c', first_name: 'Old', active: false }),
      ]}
    />,
  )
  expect(html.indexOf('Opérations')).toBeLessThan(html.indexOf('Finance'))
  expect(html).toContain('Désactivé')
})

test('the org chart nests reports under their manager, from the top down', () => {
  const html = renderToString(
    <OrgChart
      people={[
        person({ id: 'boss', first_name: 'Youssef' }),
        person({ id: 'mgr', first_name: 'Rachid', manager_id: 'boss' }),
        person({ id: 'emp', first_name: 'Mehdi', manager_id: 'mgr' }),
      ]}
    />,
  )
  // Three nested lists: root, Youssef's reports, Rachid's reports
  expect(html.match(/<ul class="tree/g)).toHaveLength(3)
  expect(html.indexOf('Youssef')).toBeLessThan(html.indexOf('Rachid'))
  expect(html.indexOf('Rachid')).toBeLessThan(html.indexOf('Mehdi'))
})
