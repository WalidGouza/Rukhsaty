export type EmployeeRecord = {
  id: string
  first_name: string
  last_name: string
  job_title: string | null
  department_id: string | null
  manager_id: string | null
  hire_date: string
  status: string
  email: string | null
  account: 'invited' | 'active' | 'deactivated' | null
  roles: string[]
}

export const ROLES = ['employee', 'manager', 'hr', 'finance', 'admin']

/** What HR may assign. The API enforces it; the screen only avoids offering what it would refuse. */
export const HR_ROLES = ['employee', 'manager']

/** HR may deactivate people who hold no other role than these. */
export function mayDeactivate(myRoles: string[], person: EmployeeRecord) {
  return myRoles.includes('admin') || person.roles.every((r) => HR_ROLES.includes(r))
}
