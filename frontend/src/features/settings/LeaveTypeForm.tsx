import { useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { t, type MessageKey } from '../../shared/i18n.ts'
import type { LeaveTypeRecord } from './leaveTypes.ts'

type Numbers = 'accrual_days_per_month' | 'carry_over_limit' | 'fixed_days_per_event' | 'backdating_limit_days' | 'document_above_days'

const text = (value: number | null | undefined) => value?.toString() ?? ''
const number = (value: string) => (value === '' ? null : Number(value))

export default function LeaveTypeForm({
  type,
  onSaved,
  onClose,
}: {
  type?: LeaveTypeRecord
  onSaved: () => void
  onClose: () => void
}) {
  const { failure } = useSession()
  const [form, setForm] = useState({
    name: type?.name ?? '',
    uses_balance: type?.uses_balance ?? false,
    is_annual: type?.is_annual ?? false,
    half_days_allowed: type?.half_days_allowed ?? true,
    requires_document: type?.requires_document ?? false,
    document_above_days: text(type?.document_above_days),
    accrual_days_per_month: text(type?.accrual_days_per_month),
    carry_over_limit: text(type?.carry_over_limit),
    fixed_days_per_event: text(type?.fixed_days_per_event),
    backdating_limit_days: text(type?.backdating_limit_days ?? 0),
  })
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api(type ? `/leave/types/${type.id}` : '/leave/types', {
        method: type ? 'PUT' : 'POST',
        body: JSON.stringify({
          ...form,
          is_annual: form.uses_balance && form.is_annual,
          accrual_days_per_month: form.uses_balance ? number(form.accrual_days_per_month) : null,
          carry_over_limit: form.uses_balance ? number(form.carry_over_limit) : null,
          document_above_days: form.requires_document ? number(form.document_above_days) : null,
          fixed_days_per_event: number(form.fixed_days_per_event),
          backdating_limit_days: number(form.backdating_limit_days) ?? 0,
        }),
      })
      onSaved()
    } catch (err) {
      setError(failure(err))
      setBusy(false)
    }
  }

  const check = (key: 'uses_balance' | 'is_annual' | 'half_days_allowed' | 'requires_document', label: MessageKey) => (
    <label className="check">
      <input type="checkbox" checked={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.checked })} />
      {t(label)}
    </label>
  )
  const amount = (key: Numbers, label: MessageKey, hint: MessageKey, limits: { min: number; max: number; step: number }) => (
    <label className="field">
      {t(label)}
      <input
        type="number"
        inputMode="decimal"
        {...limits}
        value={form[key]}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
      <span className="hint">{t(hint)}</span>
    </label>
  )

  return (
    <form className="section panel" onSubmit={onSubmit} aria-label={type?.name ?? t('type.add')}>
      <label className="field">
        {t('type.name')}
        <input
          required
          autoFocus
          maxLength={80}
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
        />
      </label>
      {check('uses_balance', 'type.usesBalance')}
      {form.uses_balance && (
        <>
          <div>
            {check('is_annual', 'type.annual')}
            <p className="sub">{t('type.annualHint')}</p>
          </div>
          <div className="row">
            {amount('accrual_days_per_month', 'type.accrual', 'type.accrualHint', { min: 0, max: 31, step: 0.5 })}
            {amount('carry_over_limit', 'type.carryOver', 'type.carryOverHint', { min: 0, max: 366, step: 0.5 })}
          </div>
        </>
      )}
      {check('half_days_allowed', 'type.halfDays')}
      {check('requires_document', 'type.document')}
      {form.requires_document &&
        amount('document_above_days', 'type.documentAbove', 'type.documentAboveHint', { min: 1, max: 365, step: 1 })}
      <div className="row">
        {amount('fixed_days_per_event', 'type.fixedDays', 'type.fixedDaysHint', { min: 0.5, max: 366, step: 0.5 })}
        {amount('backdating_limit_days', 'type.backdating', 'type.backdatingHint', { min: 0, max: 365, step: 1 })}
      </div>
      {type?.to_verify && <p className="sub">{t('type.toVerifyHint')}</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="actions actions--start">
        <button className="button button--primary button--small" type="submit" disabled={busy}>
          {t(type ? 'people.save' : 'type.create')}
        </button>
        <button className="button button--quiet button--small" type="button" onClick={onClose}>
          {t('account.cancel')}
        </button>
      </div>
    </form>
  )
}
