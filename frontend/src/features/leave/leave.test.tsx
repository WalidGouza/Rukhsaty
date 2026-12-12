import type { ReactElement } from 'react'
import { renderToString } from 'react-dom/server'
import { expect, test } from 'vitest'
import { days, formatDate } from '../../shared/i18n.ts'
import { DecisionCard } from './DecisionCard.tsx'
import { DocumentLink } from './DocumentLink.tsx'
import { datesText } from './format.ts'
import { Balances } from './LeavePage.tsx'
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
  has_document: false,
  decision_comment: null,
  created_at: '2030-02-01T09:00:00Z',
}

// React separates adjacent text with <!-- -->; read the text as a person would
const text = (el: ReactElement) => renderToString(el).replace(/<!-- -->/g, '')

const balance = (over: Partial<Balance>): Balance => ({
  leave_type_id: 't1',
  leave_type: 'Congé annuel',
  uses_balance: true,
  carried_over: 0,
  reserved_later: 0,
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

test('a request shows its dates and half days', () => {
  expect(datesText(request)).toContain('(après-midi)')
  expect(datesText({ ...request, end_date: request.start_date, start_half: false })).toBe(formatDate(request.start_date))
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

test('the decision card shows the balance before and after, and who else is away', () => {
  const html = text(
    <DecisionCard
      item={{
        request,
        employee: 'Fatima Zahra Ouazzani',
        department: 'Opérations',
        available_after_approval: 8.5,
        absent_colleagues: ['Mehdi Kettani'],
        max_absent: 1,
        coverage: [{ day: '2026-12-22', absent: ['Fatima Idrissi', 'Mehdi Kettani'] }],
      }}
      decide={async () => null}
    />,
  )
  for (const word of ['Fatima Zahra Ouazzani', 'Opérations', '13 →', '8,5 jours', 'Mehdi Kettani', 'dépasse son maximum', 'Approuver le congé', 'Refuser']) {
    expect(html).toContain(word)
  }
})

test('only people who may open a document get its link', () => {
  const given = { ...request, has_document: true }
  expect(text(<DocumentLink request={given} canOpen />)).toContain('href="/api/leave/requests/r1/document"')
  const manager = text(<DocumentLink request={given} canOpen={false} />)
  expect(manager).toContain('Justificatif fourni')
  expect(manager).not.toContain('href')
  expect(text(<DocumentLink request={request} canOpen />)).toBe('')
})
