import { expect, test } from 'vitest'
import { errorMessage } from '../../shared/i18n.ts'

test('people-management errors from the API have their own French messages', () => {
  for (const code of [
    'invalid_manager',
    'manager_is_self',
    'management_loop',
    'department_not_empty',
    'department_exists',
    'invalid_department',
    'email_taken',
  ])
    expect(errorMessage(code)).not.toBe(errorMessage('unknown'))
})
