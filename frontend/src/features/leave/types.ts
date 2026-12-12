export type LeaveType = {
  id: string
  name: string
  uses_balance: boolean
  half_days_allowed: boolean
  requires_document: boolean
  /** Only above this many working days; null: always. */
  document_above_days: number | null
  fixed_days_per_event: number | null
}

export type LeaveRequest = {
  id: string
  leave_type_id: string
  leave_type: string
  start_date: string
  end_date: string
  start_half: boolean
  end_half: boolean
  working_days: number
  status: 'DRAFT' | 'SUBMITTED' | 'APPROVED' | 'REJECTED' | 'CANCELLED'
  reason: string | null
  has_document: boolean
  decision_comment: string | null
  created_at: string
}

export type Balance = {
  leave_type_id: string
  leave_type: string
  uses_balance: boolean
  carried_over: number
  opening: number
  accrued: number
  adjustments: number
  approved: number
  pending: number
  reserved_later: number
  available: number | null
  entries: { kind: string; days: number; reason: string | null; created_at: string }[]
}

export type HistoryEntry = {
  action: string
  actor: string | null
  new_status: string | null
  comment: string | null
  at: string
}

export type CoverageDay = { day: string; absent: string[] }

export type InboxItem = {
  request: LeaveRequest
  employee: string
  department: string | null
  available_after_approval: number | null
  absent_colleagues: string[]
  max_absent: number | null
  /** Days that would go above max_absent (BR-LEAVE-12). */
  coverage: CoverageDay[]
}

export type ApprovedItem = { request: LeaveRequest; employee: string }
