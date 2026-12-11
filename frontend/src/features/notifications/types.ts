import type { LeaveRequest } from '../leave/types.ts'

export type NotificationItem = Pick<
  LeaveRequest,
  'leave_type' | 'start_date' | 'end_date' | 'start_half' | 'end_half'
> & {
  id: string
  kind: string
  entity_id: string
  read: boolean
  created_at: string
  employee: string
}

/** The latest notifications; `unread` counts the older ones too. */
export type Notifications = { unread: number; items: NotificationItem[] }

/** Where a notification leads: the request, or the calendar once there is no request to show. */
export function linkOf(n: NotificationItem): string {
  if (n.kind === 'leave_to_approve') return `/approvals#${n.entity_id}`
  if (n.kind === 'team_leave_cancelled') return '/calendar'
  return `/leave#${n.entity_id}`
}
