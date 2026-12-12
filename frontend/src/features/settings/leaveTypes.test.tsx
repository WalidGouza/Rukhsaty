import { renderToString } from 'react-dom/server'
import { expect, test } from 'vitest'
import { errorMessage } from '../../shared/i18n.ts'
import LeaveTypeRow from './LeaveTypeRow.tsx'
import { rules, type LeaveTypeRecord } from './leaveTypes.ts'

const annual: LeaveTypeRecord = {
  id: '1',
  name: 'Congé annuel',
  uses_balance: true,
  is_annual: false,
  accrual_days_per_month: 1.5,
  carry_over_limit: 0,
  half_days_allowed: true,
  requires_document: false,
  document_above_days: null,
  fixed_days_per_event: null,
  backdating_limit_days: 0,
  archived: false,
  to_verify: true,
}
const row = (over: Partial<LeaveTypeRecord>) =>
  renderToString(<LeaveTypeRow type={{ ...annual, ...over }} onEdit={() => {}} onArchive={() => {}} />)

test('a type shows its rules in a few words', () => {
  expect(rules(annual)).toBe('Avec un solde · 1,5 jours par mois · Report : 0 jour')
  expect(rules({ ...annual, uses_balance: false, half_days_allowed: false, backdating_limit_days: 3 })).toBe(
    'Sans décompte de solde · Sans demi-journées · Rétroactif : 3 jours',
  )
})

test('placeholder values are labelled until HR saves them', () => {
  expect(row({})).toContain('Valeurs à vérifier')
  expect(row({ to_verify: false })).not.toContain('Valeurs à vérifier')
})

test('an archived type can no longer be changed', () => {
  expect(row({})).toContain('Modifier')
  expect(row({ archived: true })).not.toContain('button')
})

test('leave type errors from the API have their own French messages', () => {
  for (const code of ['leave_type_exists', 'leave_type_in_use', 'leave_type_not_found', 'leave_type_archived'])
    expect(errorMessage(code)).not.toBe(errorMessage('unknown'))
})

test('a type says when a document is needed (BR-LEAVE-09)', () => {
  expect(rules(annual)).not.toContain('Justificatif')
  expect(rules({ ...annual, requires_document: true })).toMatch(/Justificatif demandé$/)
  expect(rules({ ...annual, requires_document: true, document_above_days: 4 })).toContain(
    'Justificatif demandé au-delà de 4 jours',
  )
})
