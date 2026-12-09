import { useEffect, useState } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'

/** Loads one API view; a newer path aborts the previous one, and saved changes reload it. */
export function useView<T>(path: string | null) {
  const { failure, version } = useSession()
  const [state, setState] = useState<{ key?: string; data?: T; error?: string }>({})
  const key = `${path}#${version}`
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    api<T>(path, { signal: controller.signal })
      .then((data) => setState({ key, data }))
      .catch((err) => {
        if (!controller.signal.aborted) setState({ key, error: failure(err) })
      })
    return () => controller.abort()
  }, [path, key, failure])
  // Keep showing the last data while a new range or filter loads, instead of flashing empty
  return { data: state.data, error: state.error, loading: state.key !== key }
}
