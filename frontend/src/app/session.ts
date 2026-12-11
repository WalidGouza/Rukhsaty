import { useOutletContext } from 'react-router'
import type { Profile } from '../features/employees/ProfilePage.tsx'
import type { LeaveRequest } from '../features/leave/types.ts'
import type { Notifications } from '../features/notifications/types.ts'

export type Session = {
  profile: Profile
  /** Sends the user to /login on 401, otherwise returns the French message for the error. */
  failure: (err: unknown) => string
  /** Opens the request sheet: empty, or on a draft to edit. */
  requestLeave: (draft?: LeaveRequest) => void
  /** Changes each time a request is saved or decided, so pages reload what they show. */
  version: number
  /** Tells every page (and the approvals badge) that leave data changed. */
  changed: () => void
  /** null until loaded. */
  notifications: Notifications | null
  /** Reloads the notifications and the counters in the navigation. */
  refresh: () => void
}

/** The signed-in user, for pages rendered inside Layout. */
export function useSession() {
  return useOutletContext<Session>()
}

export function initials(first: string, last: string) {
  return (first[0] ?? '') + (last[0] ?? '')
}
