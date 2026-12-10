import { expect, test } from 'vitest'
import { errorMessage } from '../../shared/i18n.ts'
import { mayDeactivate, type EmployeeRecord } from './types.ts'

test('people-management errors from the API have their own French messages', () => {
  for (const code of [
    'invalid_manager',
    'manager_is_self',
    'management_loop',
    'department_not_empty',
    'department_exists',
    'invalid_department',
    'email_taken',
    'already_active',
    'account_deactivated',
    'email_outside_domain',
    'no_account',
    'last_admin',
    'link_invalid',
    'weak_password',
  ])
    expect(errorMessage(code)).not.toBe(errorMessage('unknown'))
})

test('HR is only offered to deactivate employees and managers', () => {
  const holding = (...roles: string[]) => ({ roles }) as EmployeeRecord
  expect(mayDeactivate(['hr'], holding('employee', 'manager'))).toBe(true)
  expect(mayDeactivate(['hr'], holding())).toBe(true)
  expect(mayDeactivate(['hr'], holding('employee', 'finance'))).toBe(false)
  expect(mayDeactivate(['admin'], holding('admin'))).toBe(true)
})
