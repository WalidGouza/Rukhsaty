import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { Profile } from '../employees/ProfilePage.tsx'
import type { MyView } from '../dashboard/types.ts'
import { ApiError, api } from '../../shared/api.ts'
import { dayName, eachDay, useRestDays } from '../../shared/calendar.ts'
import { today } from '../../shared/dates.ts'
import { days, errorMessage, t } from '../../shared/i18n.ts'
import { CloseIcon, UsersIcon } from '../../shared/icons.tsx'
import { documentRule } from './format.ts'
import type { Balance, LeaveRequest, LeaveType } from './types.ts'

const MAX_DOCUMENT_BYTES = 5 * 1024 * 1024 // the API's limit
const MAX_BLOCKS = 23 // about a month of working days; longer requests show the count only

/**
 * The request leave sheet (design: RequestLeave). A native modal dialog, so focus stays inside
 * and Escape closes it; it slides in from the right and out the same way.
 */
export default function RequestSheet({
  open,
  draft,
  profile,
  failure,
  onClose,
  onSaved,
}: {
  open: boolean
  draft?: LeaveRequest
  profile: Profile
  failure: (err: unknown) => string
  onClose: () => void
  onSaved: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [types, setTypes] = useState<LeaveType[]>([])
  const [balances, setBalances] = useState<Balance[]>([])
  const [form, setForm] = useState({
    leave_type_id: draft?.leave_type_id ?? '',
    start_date: draft?.start_date ?? '',
    end_date: draft?.end_date ?? '',
    start_half: draft?.start_half ?? false,
    end_half: draft?.end_half ?? false,
    reason: draft?.reason ?? '',
  })
  const [preview, setPreview] = useState<{ days?: number; error?: string } | null>(null)
  const [away, setAway] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  // Once saved, the draft keeps its id: sending again after a refusal must not create another one
  const savedId = useRef(draft?.id)
  const [file, setFile] = useState<File | null>(null)
  const [hasDocument, setHasDocument] = useState(draft?.has_document ?? false)

  useEffect(() => {
    const el = dialog.current
    if (!el) return
    if (open && !el.open) el.showModal()
    if (!open && el.open) el.close()
  }, [open])

  const year = Number((form.start_date || today()).slice(0, 4))
  useEffect(() => {
    if (!open) return
    api<LeaveType[]>('/leave/types').then(setTypes, (err) => setError(failure(err)))
  }, [open, failure])
  useEffect(() => {
    if (!open) return
    api<Balance[]>(`/leave/balances?year=${year}`).then(setBalances, () => setBalances([]))
  }, [open, year])

  const typeId = form.leave_type_id || types[0]?.id || ''
  const type = types.find((x) => x.id === typeId)
  const halfDays = type?.half_days_allowed ?? true
  const body = JSON.stringify({
    ...form,
    leave_type_id: typeId,
    start_half: halfDays && form.start_half,
    end_half: halfDays && form.end_half,
    reason: form.reason.trim() || null,
  })
  const ready = Boolean(typeId && form.start_date && form.end_date && form.end_date >= form.start_date)

  // Live working-day count (RUK-35 AC1); a newer edit aborts the pending one
  useEffect(() => {
    if (!open || !ready) return
    const controller = new AbortController()
    api<{ working_days: number }>('/leave/requests/preview', { method: 'POST', body, signal: controller.signal })
      .then((r) => setPreview({ days: r.working_days }))
      .catch((err) => {
        if (!controller.signal.aborted)
          setPreview({ error: errorMessage(err instanceof ApiError ? err.code : undefined) })
      })
    return () => controller.abort()
  }, [open, body, ready])

  // How many colleagues are away on these dates (approved absences only, like the home page)
  useEffect(() => {
    if (!open || !ready) return
    const controller = new AbortController()
    api<MyView>(`/dashboard/me?from=${form.start_date}&to=${form.end_date}`, { signal: controller.signal })
      .then((v) => setAway(v.team.filter((p) => p.periods.length > 0).length))
      .catch(() => undefined)
    return () => controller.abort()
  }, [open, ready, form.start_date, form.end_date])

  const isRest = useRestDays(form.start_date || '2000-01-01', form.end_date || form.start_date || '2000-01-01')
  const range = ready ? eachDay(form.start_date, form.end_date, MAX_BLOCKS + 1) : []
  const balance = balances.find((b) => b.leave_type_id === typeId)
  const manager = profile.manager
  const asksDocument = Boolean(type?.requires_document || hasDocument)
  const needsDocument =
    type?.requires_document &&
    (type.document_above_days === null || (preview?.days ?? 0) > type.document_above_days)

  async function save(submit: boolean) {
    setBusy(true)
    setError(null)
    try {
      if (savedId.current) await api(`/leave/requests/${savedId.current}`, { method: 'PUT', body })
      else savedId.current = (await api<LeaveRequest>('/leave/requests', { method: 'POST', body })).id
      const base = `/leave/requests/${savedId.current}`
      if (file && asksDocument) {
        await api(`${base}/document`, { method: 'PUT', body: file, headers: { 'Content-Type': file.type } })
        setFile(null)
        setHasDocument(true)
      }
      if (submit) await api(`${base}/submit`, { method: 'POST' })
      onSaved()
      onClose()
    } catch (err) {
      setError(failure(err))
      if (savedId.current) onSaved() // the draft may be new
    } finally {
      setBusy(false)
    }
  }

  function pick(input: HTMLInputElement) {
    const chosen = input.files?.[0]
    const tooLarge = chosen !== undefined && chosen.size > MAX_DOCUMENT_BYTES
    if (tooLarge) input.value = ''
    setFile(tooLarge ? null : (chosen ?? null))
    setError(tooLarge ? t('error.document_too_large') : null)
  }

  async function removeDocument() {
    if (!confirm(t('document.confirmRemove'))) return
    try {
      await api(`/leave/requests/${savedId.current}/document`, { method: 'DELETE' })
      setHasDocument(false)
      onSaved()
    } catch (err) {
      setError(failure(err))
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    save(true)
  }

  return (
    <dialog
      ref={dialog}
      className="sheet"
      aria-labelledby="sheet-title"
      onClose={onClose}
      // A click on the dimmed page (the dialog's own box outside the form) closes it
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <form className="sheet__form" onSubmit={onSubmit}>
        <div className="sheet__body">
          <div className="sheet__head">
            <h2 id="sheet-title">{draft ? t('leave.edit') : t('sheet.title')}</h2>
            <button className="icon-button" type="button" onClick={onClose} aria-label={t('sheet.close')}>
              <CloseIcon />
            </button>
          </div>

          <fieldset className="choices">
            <legend>{t('leave.type')}</legend>
            {types.map((x) => {
              const b = balances.find((y) => y.leave_type_id === x.id)
              return (
                <label key={x.id} className="choice">
                  <input
                    type="radio"
                    name="leave_type"
                    value={x.id}
                    checked={x.id === typeId}
                    onChange={() => setForm({ ...form, leave_type_id: x.id })}
                  />
                  <span>{x.name}</span>
                  <small>{typeHint(x, b)}</small>
                </label>
              )
            })}
          </fieldset>

          <div className="row">
            <label className="field">
              {t('sheet.firstDay')}
              <input
                type="date"
                required
                value={form.start_date}
                onChange={(e) =>
                  setForm({
                    ...form,
                    start_date: e.target.value,
                    end_date: !form.end_date || form.end_date < e.target.value ? e.target.value : form.end_date,
                  })
                }
              />
            </label>
            <label className="field">
              {t('sheet.lastDay')}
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
            <div>
              <label className="check">
                <input
                  type="checkbox"
                  checked={form.start_half}
                  onChange={(e) => setForm({ ...form, start_half: e.target.checked })}
                />
                {t('sheet.startHalf')}
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={form.end_half}
                  onChange={(e) => setForm({ ...form, end_half: e.target.checked })}
                />
                {t('sheet.endHalf')}
              </label>
            </div>
          )}

          {ready && preview?.error && (
            <p className="summary summary--error" role="alert">
              {preview.error}
            </p>
          )}
          {ready && preview?.days !== undefined && (
            <section className="summary" aria-live="polite" aria-label={t('leave.preview')}>
              <p className="summary__count">
                <strong className="num">{new Intl.NumberFormat('fr-FR').format(preview.days)}</strong>
                {preview.days > 1 ? t('sheet.workingDays') : t('sheet.workingDay')}
              </p>
              {range.length <= MAX_BLOCKS && (
                <div className="summary__days" aria-hidden="true">
                  {range.map((iso, i) => {
                    const rest = isRest(iso)
                    const half =
                      (i === 0 && halfDays && form.start_half) || (i === range.length - 1 && halfDays && form.end_half)
                    const kind = rest ? 'rest' : half ? 'half' : 'on'
                    return (
                      <span key={iso} className={`summary__day summary__day--${kind}`}>
                        <i />
                        {dayName(iso)} {Number(iso.slice(8))}
                      </span>
                    )
                  })}
                </div>
              )}
              {type?.uses_balance && balance?.available != null && (
                <p>
                  {t('sheet.balanceFrom')} {type.name.toLowerCase()} {t('sheet.goesFrom')}{' '}
                  {new Intl.NumberFormat('fr-FR').format(balance.available)} {t('sheet.to')}{' '}
                  {days(balance.available - preview.days)} {t('sheet.onceApproved')} {t('sheet.reserved')}
                </p>
              )}
            </section>
          )}

          {ready && away > 0 && (
            <p className="hint-line">
              <UsersIcon />
              {away === 1 ? t('sheet.oneAway') : `${away} ${t('sheet.manyAway')}`}
            </p>
          )}

          {asksDocument && (
            <div className="section">
              <label className="field">
                <span>
                  {t('document.title')} <span className="optional">{t(needsDocument ? 'document.needed' : 'sheet.optional')}</span>
                </span>
                <input
                  key={String(hasDocument)} // emptied once the file is sent
                  type="file"
                  accept="application/pdf,image/jpeg,image/png"
                  onChange={(e) => pick(e.target)}
                />
                <span className="hint">{t(hasDocument ? 'document.replaceHint' : 'document.hint')}</span>
              </label>
              {hasDocument && (
                <button className="button button--quiet button--small" type="button" onClick={removeDocument}>
                  {t('document.remove')}
                </button>
              )}
            </div>
          )}

          <label className="field">
            <span>
              {manager ? `${t('sheet.noteFor')} ${manager}` : t('sheet.note')}{' '}
              <span className="optional">{t('sheet.optional')}</span>
            </span>
            <textarea
              maxLength={500}
              rows={2}
              value={form.reason}
              placeholder={t('sheet.notePlaceholder')}
              onChange={(e) => setForm({ ...form, reason: e.target.value })}
            />
          </label>

          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </div>

        <div className="sheet__foot actions">
          <button className="button button--secondary" type="button" disabled={busy || !ready} onClick={() => save(false)}>
            {t('leave.saveDraft')}
          </button>
          <button className="button button--primary" type="submit" disabled={busy || !ready || !!preview?.error}>
            {manager ? `${t('sheet.sendTo')} ${manager}` : t('sheet.send')}
          </button>
        </div>
      </form>
    </dialog>
  )
}

function typeHint(type: LeaveType, balance?: Balance): string {
  if (type.uses_balance && balance?.available != null) return `${days(balance.available)} ${t('sheet.left')}`
  if (type.fixed_days_per_event) return `${days(type.fixed_days_per_event)} ${t('sheet.perEvent')}`
  if (type.requires_document) return documentRule(type)
  return t('sheet.noBalance')
}
