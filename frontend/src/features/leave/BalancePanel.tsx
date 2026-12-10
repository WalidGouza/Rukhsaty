import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { t } from '../../shared/i18n.ts'
import { Balances } from './LeavePage.tsx'
import type { Balance } from './types.ts'

const thisYear = new Date().getFullYear()

/** Someone's balances (RUK-31): managers read them, HR also changes them (RUK-30, RUK-34). */
export default function BalancePanel({
  person,
  onClose,
}: {
  person: { id: string; first_name: string; last_name: string }
  onClose: () => void
}) {
  const { failure, profile, changed } = useSession()
  const [balances, setBalances] = useState<Balance[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    heading.current?.focus()
    api<Balance[]>(`/leave/balances?employee_id=${person.id}`).then(setBalances, (err) => setError(failure(err)))
  }, [person.id, failure])

  const name = `${person.first_name} ${person.last_name}`
  return (
    <section className="section panel" aria-label={`${t('leave.balances')} : ${name}`}>
      <div className="line">
        <h3 className="card-title" ref={heading} tabIndex={-1}>
          {t('leave.balances')} {thisYear} : {name}
        </h3>
        <button className="button button--quiet button--small" type="button" onClick={onClose}>
          {t('balance.close')}
        </button>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {balances ? <Balances balances={balances} /> : !error && <p className="empty">{t('common.loading')}</p>}
      {balances && profile.roles.includes('hr') && (
        <BalanceForm
          employeeId={person.id}
          types={balances.filter((b) => b.uses_balance)}
          onSaved={(saved) => {
            setBalances(balances.map((b) => (b.leave_type_id === saved.leave_type_id ? saved : b)))
            changed() // it may be the caller's own balance
          }}
        />
      )}
    </section>
  )
}

const ACTIONS = ['add', 'remove', 'opening'] as const

function BalanceForm({
  employeeId,
  types,
  onSaved,
}: {
  employeeId: string
  types: Balance[]
  onSaved: (balance: Balance) => void
}) {
  const { failure } = useSession()
  const empty = { days: '', reason: '' }
  const [typeId, setTypeId] = useState(types[0]?.leave_type_id)
  const [action, setAction] = useState<(typeof ACTIONS)[number]>('add')
  const [form, setForm] = useState(empty)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null)
  if (types.length === 0) return <p className="sub">{t('balance.noType')}</p>
  const opening = action === 'opening'

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setNotice(null)
    const body = { employee_id: employeeId, leave_type_id: typeId, reason: form.reason.trim() || null }
    const count = Number(form.days)
    try {
      onSaved(
        await api<Balance>(`/leave/balances/${opening ? 'opening' : 'adjustments'}`, {
          method: 'POST',
          body: JSON.stringify(
            opening
              ? { ...body, days: count, period: thisYear }
              : { ...body, days: action === 'remove' ? -count : count },
          ),
        }),
      )
      setForm(empty)
      setNotice({ text: t('people.saved') })
    } catch (err) {
      setNotice({ text: failure(err), error: true })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="section" onSubmit={onSubmit} aria-label={t('balance.change')}>
      <h4 className="card-title">{t('balance.change')}</h4>
      <div className="row">
        {types.length > 1 && (
          <label className="field">
            {t('leave.type')}
            <select value={typeId} onChange={(e) => setTypeId(e.target.value)}>
              {types.map((b) => (
                <option key={b.leave_type_id} value={b.leave_type_id}>
                  {b.leave_type}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="field">
          {t('balance.action')}
          <select value={action} onChange={(e) => setAction(e.target.value as typeof action)}>
            {ACTIONS.map((a) => (
              <option key={a} value={a}>
                {t(`balance.${a}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          {t('balance.days')}
          <input
            type="number"
            inputMode="decimal"
            required
            min={opening ? 0 : 0.5}
            max={366}
            step={0.5}
            value={form.days}
            onChange={(e) => setForm({ ...form, days: e.target.value })}
          />
        </label>
      </div>
      {opening && <p className="sub">{t('balance.openingHint')}</p>}
      <label className="field">
        <span>
          {t('balance.reason')} {opening && <span className="optional">({t('balance.optional')})</span>}
        </span>
        <input
          required={!opening}
          pattern=".*\S.*"
          maxLength={500}
          value={form.reason}
          onChange={(e) => setForm({ ...form, reason: e.target.value })}
        />
        <span className="hint">{t('balance.reasonHint')}</span>
      </label>
      {notice && (
        <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}
      <div className="actions actions--start">
        <button className="button button--primary button--small" type="submit" disabled={busy}>
          {t('people.save')}
        </button>
      </div>
    </form>
  )
}
