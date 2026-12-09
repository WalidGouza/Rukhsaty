import type { CSSProperties } from 'react'
import { dayName } from '../../shared/calendar.ts'
import { t } from '../../shared/i18n.ts'
import { describe, stitches } from './availability.ts'
import type { Period } from './types.ts'

export type Thread = {
  id: string
  name: string
  role: string | null
  initials: string
  periods: Period[]
}

/** The loom: each person is a row (thread), each day a block (stitch). Scrolls inside its card. */
export function Loom({
  days,
  threads,
  isRest,
  today,
}: {
  days: string[]
  threads: Thread[]
  isRest: (iso: string) => boolean
  today: string
}) {
  const style = { '--days': days.length } as CSSProperties
  return (
    <div className="scroll-x">
      <div className="loom" style={style} role="group" aria-label={t('loom.label')}>
        <div className="loom__row loom__row--head" aria-hidden="true">
          <span />
          {days.map((d) => (
            <span
              key={d}
              className={`loom__day${d === today ? ' loom__day--today' : isRest(d) ? ' loom__day--rest' : ''}`}
            >
              <small>{dayName(d)}</small>
              <b>{Number(d.slice(8))}</b>
            </span>
          ))}
        </div>
        {threads.map((thread, i) => {
          const marks = stitches(thread.periods, days)
          return (
            <div key={thread.id} className="loom__row">
              <div className="who">
                <span className={`avatar${AVATARS[i % AVATARS.length]}`} aria-hidden="true">
                  {thread.initials}
                </span>
                <div aria-hidden="true">
                  <span className="name">{thread.name}</span>
                  {thread.role && <span className="role">{thread.role}</span>}
                </div>
                <span className="sr-only">{describe(thread.name, thread.periods)}</span>
              </div>
              {days.map((d) => (
                <span
                  key={d}
                  aria-hidden="true"
                  className={`cell${marks.has(d) ? ` cell--${marks.get(d)}` : isRest(d) ? ' cell--rest' : ''}`}
                />
              ))}
            </div>
          )
        })}
      </div>
    </div>
  )
}

const AVATARS = ['', ' avatar--mint', ' avatar--saffron']

/** The small 14-day strip of the manager's team table. */
export function Strip({
  days,
  periods,
  isRest,
  label,
}: {
  days: string[]
  periods: Period[]
  isRest: (iso: string) => boolean
  label: string
}) {
  const marks = stitches(periods, days)
  return (
    <div className="strip" style={{ '--days': days.length } as CSSProperties} role="img" aria-label={label}>
      {days.map((d) => (
        <span
          key={d}
          className={`cell${marks.has(d) ? ` cell--${marks.get(d)}` : isRest(d) ? ' cell--rest' : ''}`}
        />
      ))}
    </div>
  )
}

