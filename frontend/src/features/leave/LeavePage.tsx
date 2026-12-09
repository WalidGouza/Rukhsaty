import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { ApiError, api } from '../../shared/api.ts'
import { days, errorMessage, formatDate, formatDateTime, label, t } from '../../shared/i18n.ts'
import type { Balance, HistoryEntry, LeaveRequest, LeaveType } from './types.ts'

const thisYear = new Date().getFullYear()

/** Today as YYYY-MM-DD in local time, comparable with API dates. */
function today() {
  const now = new Date()
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
}
const STATUSES = ['DRAFT', 'SUBMITTED', 'APPROVED', 'REJECTED', 'CANCELLED'] as const

export default function LeavePage() {
  const { failure } = useSession()
  const [types, setTypes] = useState<LeaveType[]>([])
  const [balances, setBalances] = useState<Balance[] | null>(null)
  const [requests, setRequests] = useState<LeaveRequest[] | null>(null)
  const [filter, setFilter] = useState({ status: '', year: '' })
  const balanceYear = Number(filter.year) || thisYear
  const [editing, setEditing] = useState<LeaveRequest | null>(null)
  const [formKey, setFormKey] = useState(0)
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)

  const reload = useCallback(() => {
    const query = new URLSearchParams()
    if (filter.year) query.set('year', filter.year)
    if (filter.status) query.set('status', filter.status)
    Promise.all([
      api<Balance[]>(`/leave/balances?year=${balanceYear}`),
      api<LeaveRequest[]>(`/leave/requests?${query}`),
    ])
      .then(([b, r]) => {
        setBalances(b)
        setRequests(r)
      })
      .catch((err) => setNotice({ text: failure(err), error: true }))
  }, [failure, filter, balanceYear])

  useEffect(() => {
    api<LeaveType[]>('/leave/types')
      .then(setTypes)
      .catch((err) => setNotice({ text: failure(err), error: true }))
  }, [failure])
  useEffect(reload, [reload])

  async function act(run: () => Promise<unknown>, done: string) {
    try {
      await run()
      setNotice({ text: done })
      reload()
      return true
    } catch (err) {
      setNotice({ text: failure(err), error: true })
      return false
    }
  }

  return (
    <div className="stack">
      <h1 className="title">{t('leave.title')}</h1>
      {notice && (
        <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}

      <section aria-labelledby="balances-title" className="stack stack--tight">
        <h2 id="balances-title" className="section-title">
          {t('leave.balances')} {balanceYear}
        </h2>
        {balances === null ? <p className="muted">{t('common.loading')}</p> : <Balances balances={balances} />}
      </section>

      <RequestForm
        key={editing?.id ?? `new-${formKey}`}
        types={types}
        editing={editing}
        onDone={() => {
          setEditing(null)
          setFormKey((k) => k + 1)
        }}
        act={act}
      />

      <section aria-labelledby="requests-title" className="stack stack--tight">
        <div className="section-head">
          <h2 id="requests-title" className="section-title">
            {t('leave.requests')}
          </h2>
          <div className="filters">
            <select
              aria-label={t('leave.status')}
              value={filter.status}
              onChange={(e) => setFilter({ ...filter, status: e.target.value })}
            >
              <option value="">{t('leave.allStatuses')}</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {label('status', s)}
                </option>
              ))}
            </select>
            <select
              aria-label={t('leave.year')}
              value={filter.year}
              onChange={(e) => setFilter({ ...filter, year: e.target.value })}
            >
              <option value="">{t('leave.allYears')}</option>
              {[thisYear - 1, thisYear, thisYear + 1].map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </div>
        </div>
        {requests === null && <p className="muted">{t('common.loading')}</p>}
        {requests?.length === 0 && <p className="muted">{t('leave.noRequests')}</p>}
        <ul className="list">
          {requests?.map((request) => (
            <RequestRow
              key={request.id}
              request={request}
              onEdit={() => {
                setEditing(request)
                document.getElementById('request-form')?.scrollIntoView({ behavior: 'smooth' })
              }}
              act={act}
            />
          ))}
        </ul>
      </section>
    </div>
  )
}

export function Balances({ balances }: { balances: Balance[] }) {
  return (
    <div className="balances">
      {balances.map((b) => (
        <article key={b.leave_type_id} className="card card--compact balance">
          <h3 className="balance__type">{b.leave_type}</h3>
          <p className="balance__figure">
            {b.available === null ? days(b.approved + b.pending) : days(b.available)}
            <span className="muted"> {b.available === null ? t('leave.taken') : t('leave.available')}</span>
          </p>
          {b.uses_balance && (
            <details className="balance__details">
              <summary>{t('leave.entries')}</summary>
              <dl className="figures">
                <dt>{t('leave.opening')}</dt>
                <dd>{days(b.opening)}</dd>
                <dt>{t('leave.accrued')}</dt>
                <dd>{days(b.accrued)}</dd>
                <dt>{t('leave.adjustments')}</dt>
                <dd>{days(b.adjustments)}</dd>
                <dt>{t('leave.approved')}</dt>
                <dd>− {days(b.approved)}</dd>
                <dt>{t('leave.pending')}</dt>
                <dd>− {days(b.pending)}</dd>
              </dl>
              {b.entries.length === 0 ? (
                <p className="muted small">{t('leave.noEntries')}</p>
              ) : (
                <ul className="entries">
                  {b.entries.map((e) => (
                    <li key={e.created_at + e.kind + e.days}>
                      <span>{label('entry', e.kind)}</span>
                      <span>{days(e.days)}</span>
                      {e.reason && <span className="muted small">{e.reason}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </details>
          )}
        </article>
      ))}
    </div>
  )
}

type Act = (run: () => Promise<unknown>, done: string) => Promise<boolean>

function RequestForm({
  types,
  editing,
  onDone,
  act,
}: {
  types: LeaveType[]
  editing: LeaveRequest | null
  onDone: () => void
  act: Act
}) {
  const [form, setForm] = useState({
    leave_type_id: editing?.leave_type_id ?? '',
    start_date: editing?.start_date ?? '',
    end_date: editing?.end_date ?? '',
    start_half: editing?.start_half ?? false,
    end_half: editing?.end_half ?? false,
    reason: editing?.reason ?? '',
  })
  const [preview, setPreview] = useState<{ days?: number; error?: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const typeId = form.leave_type_id || types[0]?.id || ''
  const halfDays = types.find((type) => type.id === typeId)?.half_days_allowed ?? true
  const payload = {
    ...form,
    leave_type_id: typeId,
    start_half: halfDays && form.start_half,
    end_half: halfDays && form.end_half,
    reason: form.reason.trim() || null,
  }
  const body = JSON.stringify(payload)
  const ready = Boolean(typeId && form.start_date && form.end_date)

  // Live working-day count (RUK-35 AC1); a newer edit aborts the pending one
  useEffect(() => {
    if (!ready) return
    const controller = new AbortController()
    api<{ working_days: number }>('/leave/requests/preview', { method: 'POST', body, signal: controller.signal })
      .then((r) => setPreview({ days: r.working_days }))
      .catch((err) => {
        if (!controller.signal.aborted)
          setPreview({ error: errorMessage(err instanceof ApiError ? err.code : undefined) })
      })
    return () => controller.abort()
  }, [body, ready])

  async function save(submit: boolean) {
    setBusy(true)
    const ok = await act(async () => {
      const draft = editing
        ? await api<LeaveRequest>(`/leave/requests/${editing.id}`, { method: 'PUT', body })
        : await api<LeaveRequest>('/leave/requests', { method: 'POST', body })
      if (submit) await api(`/leave/requests/${draft.id}/submit`, { method: 'POST' })
    }, submit ? t('leave.submitted') : t('leave.saved'))
    setBusy(false)
    if (ok) onDone()
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    save(true)
  }

  return (
    <form id="request-form" className="card stack stack--tight" onSubmit={onSubmit} aria-labelledby="form-title">
      <h2 id="form-title" className="section-title">
        {editing ? t('leave.edit') : t('leave.new')}
      </h2>
      <label className="field">
        <span>{t('leave.type')}</span>
        <select value={typeId} onChange={(e) => setForm({ ...form, leave_type_id: e.target.value })}>
          {types.map((type) => (
            <option key={type.id} value={type.id}>
              {type.name}
            </option>
          ))}
        </select>
      </label>
      <div className="row">
        <label className="field">
          <span>{t('leave.start')}</span>
          <input
            type="date"
            required
            value={form.start_date}
            onChange={(e) =>
              setForm({ ...form, start_date: e.target.value, end_date: form.end_date || e.target.value })
            }
          />
        </label>
        <label className="field">
          <span>{t('leave.end')}</span>
          <input
            type="date"
            required
            min={form.start_date || undefined}
            value={form.end_date}
            onChange={(e) => setForm({ ...form, end_date: e.target.value })}
          />
        </label>
      </div>
      {halfDays && (
        <div className="row row--checks">
          <label className="check">
            <input
              type="checkbox"
              checked={form.start_half}
              onChange={(e) => setForm({ ...form, start_half: e.target.checked })}
            />
            {t('leave.startHalf')}
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={form.end_half}
              onChange={(e) => setForm({ ...form, end_half: e.target.checked })}
            />
            {t('leave.endHalf')}
          </label>
        </div>
      )}
      <label className="field">
        <span>{t('leave.reason')}</span>
        <input maxLength={500} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
      </label>
      <p className={preview?.error ? 'preview preview--error' : 'preview'} aria-live="polite">
        {ready && preview && (preview.error ?? `${t('leave.preview')} : ${days(preview.days ?? 0)} ${(preview.days ?? 0) > 1 ? 'ouvrés' : 'ouvré'}`)}
      </p>
      <div className="actions">
        <button className="button button--primary" type="submit" disabled={busy || !ready}>
          {t('leave.submit')}
        </button>
        <button className="button button--secondary" type="button" disabled={busy || !ready} onClick={() => save(false)}>
          {t('leave.saveDraft')}
        </button>
        {editing && (
          <button className="button button--quiet" type="button" onClick={onDone}>
            {t('leave.cancelEdit')}
          </button>
        )}
      </div>
    </form>
  )
}

export function Dates({ request }: { request: LeaveRequest }) {
  const start = formatDate(request.start_date) + (request.start_half ? ' (après-midi)' : '')
  const end = formatDate(request.end_date) + (request.end_half ? ' (matin)' : '')
  return (
    <span>
      {request.start_date === request.end_date && !request.start_half && !request.end_half ? start : `${start} → ${end}`}
      <span className="muted"> · {days(request.working_days)}</span>
    </span>
  )
}

function RequestRow({ request, onEdit, act }: { request: LeaveRequest; onEdit: () => void; act: Act }) {
  const [history, setHistory] = useState<HistoryEntry[] | null>(null)
  const base = `/leave/requests/${request.id}`

  function toggleHistory(open: boolean) {
    if (open && history === null) api<HistoryEntry[]>(`${base}/history`).then(setHistory, () => setHistory([]))
  }

  return (
    <li className="card card--compact request">
      <div className="request__main">
        <div>
          <p className="request__type">{request.leave_type}</p>
          <Dates request={request} />
        </div>
        <span className={`status status--${request.status.toLowerCase()}`}>{label('status', request.status)}</span>
      </div>
      {request.decision_comment && (
        <p className="small">
          <span className="muted">{t('leave.decision')} : </span>
          {request.decision_comment}
        </p>
      )}
      <div className="actions actions--small">
        {request.status === 'DRAFT' && (
          <>
            <button
              className="button button--primary button--small"
              type="button"
              onClick={() => act(() => api(`${base}/submit`, { method: 'POST' }), t('leave.submitted'))}
            >
              {t('leave.submit')}
            </button>
            <button className="button button--secondary button--small" type="button" onClick={onEdit}>
              {t('leave.modify')}
            </button>
            <button
              className="button button--quiet button--small"
              type="button"
              onClick={() => confirm(t('leave.confirmDelete')) && act(() => api(base, { method: 'DELETE' }), t('leave.deleted'))}
            >
              {t('leave.delete')}
            </button>
          </>
        )}
        {(request.status === 'SUBMITTED' || (request.status === 'APPROVED' && request.start_date > today())) && (
          <button
            className="button button--quiet button--small"
            type="button"
            onClick={() => confirm(t('leave.confirmCancel')) && act(() => api(`${base}/cancel`, { method: 'POST' }), t('leave.cancelled'))}
          >
            {t('leave.cancel')}
          </button>
        )}
      </div>
      {request.status !== 'DRAFT' && (
        <details onToggle={(e) => toggleHistory(e.currentTarget.open)}>
          <summary className="small">{t('leave.history')}</summary>
          {history === null ? (
            <p className="muted small">{t('common.loading')}</p>
          ) : (
            <ol className="timeline">
              {history.map((h) => (
                <li key={h.at + h.action}>
                  <strong>{label('history', h.action)}</strong>
                  {h.actor && <span> · {h.actor}</span>}
                  <span className="muted"> · {formatDateTime(h.at)}</span>
                  {h.comment && <p className="small">{h.comment}</p>}
                </li>
              ))}
            </ol>
          )}
        </details>
      )}
    </li>
  )
}
