import { useOutletContext } from 'react-router'
import type { Profile } from '../features/employees/ProfilePage.tsx'

export type Session = {
  profile: Profile
  /** Sends the user to /login on 401, otherwise returns the French message for the error. */
  failure: (err: unknown) => string
}

/** The signed-in user, for pages rendered inside Layout. */
export function useSession() {
  return useOutletContext<Session>()
}
