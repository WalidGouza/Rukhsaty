import { renderToString } from 'react-dom/server'
import { MemoryRouter } from 'react-router'
import { expect, test } from 'vitest'
import { NotificationList } from './NotificationsPage.tsx'
import { linkOf, type NotificationItem } from './types.ts'

const item = (over: Partial<NotificationItem>): NotificationItem => ({
  id: 'n1',
  kind: 'leave_to_approve',
  entity_id: 'r1',
  read: false,
  created_at: '2030-02-01T09:00:00Z',
  employee: 'Fatima Test',
  leave_type: 'Congé annuel',
  start_date: '2030-03-04',
  end_date: '2030-03-05',
  start_half: false,
  end_half: false,
  ...over,
})

const html = (over: Partial<NotificationItem>) =>
  renderToString(
    <MemoryRouter>
      <NotificationList items={[item(over)]} open={() => undefined} />
    </MemoryRouter>,
  ).replace(/<!-- -->/g, '')

test('each notification leads to what it is about', () => {
  expect(linkOf(item({}))).toBe('/approvals#r1')
  expect(linkOf(item({ kind: 'leave_rejected' }))).toBe('/leave#r1')
  expect(linkOf(item({ kind: 'team_leave_cancelled' }))).toBe('/calendar')
})

test('a team notification names the person, my own does not', () => {
  expect(html({})).toContain('Fatima Test · Demande à approuver')
  const own = html({ kind: 'leave_approved' })
  expect(own).toContain('Votre congé est approuvé')
  expect(own).not.toContain('Fatima')
})

test('unread notifications are announced, not only coloured', () => {
  expect(html({})).toContain('Non lue')
  expect(html({ read: true })).not.toContain('Non lue')
})
