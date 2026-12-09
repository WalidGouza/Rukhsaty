/** Availability values come from the API; v2 adds "on_mission" without frontend changes. */
export type Period = {
  start_date: string
  end_date: string
  status: string
  leave_type: string | null
}

export type Person = {
  id: string
  first_name: string
  last_name: string
  job_title: string | null
  department: string | null
  status: string
  periods: Period[]
}

export type Range = { start: string; end: string }

export type MyView = { range: Range; manager: Person | null; team: Person[] }

export type TeamMember = Person & { balances: { leave_type: string; available: number }[] }

export type TeamView = { range: Range; members: TeamMember[]; pending_decisions: number }

export type OrgPerson = Person & { manager_id: string | null; manager: string | null; active: boolean }

export type Option = { id: string; name: string }

export type OrganizationView = {
  range: Range
  people: OrgPerson[]
  away_today: { department: string | null; count: number; total: number }[]
  departments: Option[]
  managers: Option[]
}
