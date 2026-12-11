import { useEffect } from 'react'
import { useLocation, useNavigate } from 'react-router'

/** Brings the element named in the address (#id) into view, once the page has loaded its data.
 * The #id is then dropped, so reloading the data doesn't jump back to it. */
export function useLinkTarget(ready: boolean, onMissing?: () => void) {
  const { hash, pathname } = useLocation()
  const navigate = useNavigate()
  useEffect(() => {
    if (!ready || !hash) return
    const target = document.getElementById(hash.slice(1))
    if (target) {
      target.focus({ preventScroll: true })
      target.scrollIntoView({ block: 'center' })
    } else onMissing?.()
    navigate(pathname, { replace: true })
  }, [ready, hash, pathname, navigate, onMissing])
}
