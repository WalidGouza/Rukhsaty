import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { formatDate, t, type MessageKey } from '../../shared/i18n.ts'
import BalancePanel from '../leave/BalancePanel.tsx'
import AccountPanel from './AccountPanel.tsx'
import { mayDeactivate, type EmployeeRecord } from './types.ts'

export type Department = { id: string; name: string; archived: boolean; max_absent: number | null }

type Notice = { text: string; error?: boolean } | null

/** HR and Admin: departments, employee records (RUK-25) and their accounts (RUK-22/26/27). The API enforces every rule. */
export default function PeoplePage() {
  const { failure, profile } = useSession()
  const [departments, setDepartments] = useState<Department[] | null>(null)
  const [people, setPeople] = useState<EmployeeRecord[] | null>(null)
  const [editing, setEditing] = useState<EmployeeRecord | null>(null)
  const [formKey, setFormKey] = useState(0)
  const [query, setQuery] = useState('')
  const [panel, setPanel] = useState<{ id: string; mode: 'invite' | 'roles' | 'balances' } | null>(null)
  const [notice, setNotice] = useState<Notice>(null)

  const reload = useCallback(() => {
    Promise.all([
      api<Department[]>('/departments?include_archived=true'),
      api<EmployeeRecord[]>('/employees'),
    ])
      .then(([d, p]) => {
        setDepartments(d)
        setPeople(p)
      })
      .catch((err) => setNotice({ text: failure(err), error: true }))
  }, [failure])

  useEffect(reload, [reload])

  const say = (text: string) => setNotice({ text })
  const byId = new Map(people?.map((p) => [p.id, p]))
  const deptName = new Map(departments?.map((d) => [d.id, d.name]))
  const needle = query.trim().toLowerCase()
  const shown = people?.filter((p) => `${p.first_name} ${p.last_name}`.toLowerCase().includes(needle))

  async function setActive(p: EmployeeRecord, active: boolean) {
    if (!active && !window.confirm(`${p.first_name} ${p.last_name}\n\n${t('account.deactivateConfirm')}`)) return
    try {
      await api(`/employees/${p.id}/${active ? 'reactivate' : 'deactivate'}`, { method: 'POST' })
      setPanel(null)
      say(t(active ? 'account.reactivated' : 'account.deactivated'))
      reload()
    } catch (err) {
      setNotice({ text: failure(err), error: true })
      window.scrollTo({ top: 0, behavior: 'smooth' }) // the message is at the top of a long list
    }
  }

  function done(text: string) {
    setEditing(null)
    setFormKey((k) => k + 1)
    say(text)
    reload()
  }

  return (
    <>
      <header className="page-head">
        <h1 className="display">{t('people.title')}</h1>
      </header>
      {notice && (
        <p className={notice.error ? 'error' : 'notice'} role={notice.error ? 'alert' : 'status'}>
          {notice.text}
        </p>
      )}

      <EmployeeForm
        key={editing?.id ?? `new-${formKey}`}
        editing={editing}
        departments={departments?.filter((d) => !d.archived || d.id === editing?.department_id) ?? []}
        people={people?.filter((p) => p.status === 'active' && p.id !== editing?.id) ?? []}
        onSaved={done}
        onCancel={() => setEditing(null)}
      />

      <section aria-labelledby="employees" className="card">
        <div className="card-head">
          <h2 id="employees" className="section-title">
            {t('people.employees')}
          </h2>
        </div>
        <div className="filters">
          <input
            type="search"
            aria-label={t('home.search')}
            placeholder={t('home.search')}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        {!shown ? (
          <p className="empty">{t('common.loading')}</p>
        ) : shown.length === 0 ? (
          <p className="empty">{t('home.nobodyFound')}</p>
        ) : (
          <ul className="rows">
            {shown.map((p) => {
              const manager = p.manager_id ? byId.get(p.manager_id) : undefined
              return (
                <li key={p.id} className="section">
                  <div className={`line${p.status !== 'active' ? ' inactive' : ''}`}>
                    <div className="grow">
                      <p className="line__title">
                        {p.first_name} {p.last_name}
                      </p>
                      <p className="sub">
                        {[p.job_title, p.department_id && deptName.get(p.department_id)].filter(Boolean).join(' · ') ||
                          t('profile.none')}
                      </p>
                      <p className="sub">
                        {manager ? `${t('profile.manager')} : ${manager.first_name} ${manager.last_name} · ` : ''}
                        {t('people.hired')} {formatDate(p.hire_date)}
                      </p>
                      {p.email && <p className="sub">{p.email}</p>}
                      {p.roles.length > 0 && (
                        <p className="sub">
                          {t('profile.roles')} : {p.roles.map((r) => t(`role.${r}` as MessageKey)).join(', ')}
                        </p>
                      )}
                    </div>
                    {p.status !== 'active' ? (
                      <span className="chip chip--deactivated">{t('home.deactivated')}</span>
                    ) : p.account === 'invited' ? (
                      <span className="chip chip--pending">{t('account.pending')}</span>
                    ) : (
                      !p.account && <span className="chip">{t('account.none')}</span>
                    )}
                  </div>
                  <div className="actions actions--start">
                    <button
                      className="button button--secondary button--small"
                      type="button"
                      onClick={() => {
                        setEditing(p)
                        document.getElementById('employee-form')?.scrollIntoView({ behavior: 'smooth' })
                      }}
                    >
                      {t('people.edit')}
                    </button>
                    {profile.roles.includes('hr') && (
                      <button
                        className="button button--secondary button--small"
                        type="button"
                        onClick={() => setPanel({ id: p.id, mode: 'balances' })}
                      >
                        {t('leave.balances')}
                      </button>
                    )}
                    {p.status === 'active' && p.account !== 'active' && (
                      <button
                        className="button button--secondary button--small"
                        type="button"
                        onClick={() => setPanel({ id: p.id, mode: 'invite' })}
                      >
                        {t(p.account ? 'account.inviteAgain' : 'account.invite')}
                      </button>
                    )}
                    {p.account === 'active' && (
                      <button
                        className="button button--secondary button--small"
                        type="button"
                        onClick={() => setPanel({ id: p.id, mode: 'roles' })}
                      >
                        {t('account.roles')}
                      </button>
                    )}
                    {mayDeactivate(profile.roles, p) &&
                      (p.status === 'active' ? (
                        <button
                          className="button button--danger button--small"
                          type="button"
                          onClick={() => void setActive(p, false)}
                        >
                          {t('account.deactivate')}
                        </button>
                      ) : (
                        <button
                          className="button button--secondary button--small"
                          type="button"
                          onClick={() => void setActive(p, true)}
                        >
                          {t('account.reactivate')}
                        </button>
                      ))}
                  </div>
                  {panel?.id === p.id && panel.mode === 'balances' && (
                    <BalancePanel person={p} onClose={() => setPanel(null)} />
                  )}
                  {panel?.id === p.id && panel.mode !== 'balances' && (
                    <AccountPanel
                      key={panel.mode}
                      person={p}
                      mode={panel.mode}
                      onDone={(text) => (say(text), reload())}
                      onClose={() => setPanel(null)}
                    />
                  )}
                </li>
              )
            })}
          </ul>
        )}
      </section>

      <Departments departments={departments} onChanged={(text) => (say(text), reload())} />
    </>
  )
}

function EmployeeForm({
  editing,
  departments,
  people,
  onSaved,
  onCancel,
}: {
  editing: EmployeeRecord | null
  departments: Department[]
  people: EmployeeRecord[]
  onSaved: (text: string) => void
  onCancel: () => void
}) {
  const { failure } = useSession()
  const [error, setError] = useState<string | null>(null)
  const [form, setForm] = useState({
    first_name: editing?.first_name ?? '',
    last_name: editing?.last_name ?? '',
    job_title: editing?.job_title ?? '',
    department_id: editing?.department_id ?? '',
    manager_id: editing?.manager_id ?? '',
    hire_date: editing?.hire_date ?? '',
    email: '',
  })
  const [busy, setBusy] = useState(false)

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    const body = {
      first_name: form.first_name,
      last_name: form.last_name,
      job_title: form.job_title.trim() || null,
      department_id: form.department_id || null,
      manager_id: form.manager_id || null,
      hire_date: form.hire_date,
      ...(editing ? {} : { email: form.email.trim() || null }),
    }
    try {
      await api(editing ? `/employees/${editing.id}` : '/employees', {
        method: editing ? 'PUT' : 'POST',
        body: JSON.stringify(body),
      })
      onSaved(editing ? t('people.saved') : t('people.created'))
    } catch (err) {
      setError(failure(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form id="employee-form" className="card" onSubmit={onSubmit} aria-labelledby="employee-form-title">
      <h2 id="employee-form-title" className="section-title">
        {editing ? `${t('people.edit')} : ${editing.first_name} ${editing.last_name}` : t('people.new')}
      </h2>
      <div className="row">
        <label className="field">
          <span>{t('people.firstName')}</span>
          <input required maxLength={100} value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
        </label>
        <label className="field">
          <span>{t('people.lastName')}</span>
          <input required maxLength={100} value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
        </label>
      </div>
      <div className="row">
        <label className="field">
          <span>{t('people.jobTitle')}</span>
          <input maxLength={120} value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} />
        </label>
        <label className="field">
          <span>{t('people.hireDate')}</span>
          <input type="date" required value={form.hire_date} onChange={(e) => setForm({ ...form, hire_date: e.target.value })} />
        </label>
      </div>
      <div className="row">
        <label className="field">
          <span>{t('profile.department')}</span>
          <select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>
            <option value="">{t('home.noDepartment')}</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>{t('profile.manager')}</span>
          <select value={form.manager_id} onChange={(e) => setForm({ ...form, manager_id: e.target.value })}>
            <option value="">{t('people.noManager')}</option>
            {people.map((p) => (
              <option key={p.id} value={p.id}>
                {p.first_name} {p.last_name}
              </option>
            ))}
          </select>
        </label>
      </div>
      {!editing && (
        <label className="field">
          <span>{t('people.email')}</span>
          <input
            type="email"
            maxLength={320}
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            aria-describedby="email-hint"
          />
          <span id="email-hint" className="sub">
            {t('people.emailHint')}
          </span>
        </label>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button className="button button--primary" type="submit" disabled={busy}>
          {editing ? t('people.save') : t('people.create')}
        </button>
        {editing && (
          <button className="button button--quiet" type="button" onClick={onCancel}>
            {t('leave.cancelEdit')}
          </button>
        )}
      </div>
    </form>
  )
}

function Departments({
  departments,
  onChanged,
}: {
  departments: Department[] | null
  onChanged: (text: string) => void
}) {
  const { failure, profile } = useSession()
  const [error, setError] = useState<string | null>(null)
  const [limiting, setLimiting] = useState<{ id: string; value: string } | null>(null)
  const [name, setName] = useState('')
  const [renaming, setRenaming] = useState<{ id: string; name: string } | null>(null)

  async function run(call: Promise<unknown>, text: string) {
    setError(null)
    try {
      await call
      onChanged(text)
      return true
    } catch (err) {
      setError(failure(err))
      return false
    }
  }

  async function create(event: FormEvent) {
    event.preventDefault()
    if (await run(api('/departments', { method: 'POST', body: JSON.stringify({ name }) }), t('people.deptCreated')))
      setName('')
  }

  async function rename(event: FormEvent) {
    event.preventDefault()
    if (!renaming) return
    const body = JSON.stringify({ name: renaming.name })
    if (await run(api(`/departments/${renaming.id}`, { method: 'PUT', body }), t('people.deptRenamed'))) setRenaming(null)
  }

  async function limit(event: FormEvent) {
    event.preventDefault()
    if (!limiting) return
    const body = JSON.stringify({ max_absent: limiting.value === '' ? null : Number(limiting.value) })
    if (await run(api(`/departments/${limiting.id}/max-absent`, { method: 'PUT', body }), t('people.saved')))
      setLimiting(null)
  }

  return (
    <section aria-labelledby="departments" className="card">
      <h2 id="departments" className="section-title">
        {t('people.departments')}
      </h2>
      <form className="filters" onSubmit={create}>
        <input
          aria-label={t('people.newDept')}
          placeholder={t('people.newDept')}
          required
          maxLength={120}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button className="button button--primary button--small" type="submit">
          {t('people.add')}
        </button>
      </form>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!departments ? (
        <p className="empty">{t('common.loading')}</p>
      ) : departments.length === 0 ? (
        <p className="empty">{t('people.noDepts')}</p>
      ) : (
        <ul className="rows">
          {departments.map((d) => (
            <li key={d.id} className={`section${d.archived ? ' inactive' : ''}`}>
              {renaming?.id === d.id ? (
                <form className="filters" onSubmit={rename}>
                  <input
                    aria-label={t('people.rename')}
                    required
                    maxLength={120}
                    autoFocus
                    value={renaming.name}
                    onChange={(e) => setRenaming({ id: d.id, name: e.target.value })}
                  />
                  <button className="button button--primary button--small" type="submit">
                    {t('people.save')}
                  </button>
                  <button className="button button--quiet button--small" type="button" onClick={() => setRenaming(null)}>
                    {t('leave.cancelEdit')}
                  </button>
                </form>
              ) : (
                <div className="line">
                  <div className="grow">
                    <p className="line__title">{d.name}</p>
                    {d.max_absent !== null && (
                      <p className="sub">
                        {t('people.limitIs')} {d.max_absent}
                      </p>
                    )}
                  </div>
                  {d.archived ? (
                    <span className="chip chip--deactivated">{t('people.archived')}</span>
                  ) : (
                    <div className="actions actions--start">
                      <button
                        className="button button--secondary button--small"
                        type="button"
                        onClick={() => setRenaming({ id: d.id, name: d.name })}
                      >
                        {t('people.rename')}
                      </button>
                      {profile.roles.includes('hr') && (
                        <button
                          className="button button--secondary button--small"
                          type="button"
                          onClick={() => setLimiting({ id: d.id, value: d.max_absent?.toString() ?? '' })}
                        >
                          {t('people.limit')}
                        </button>
                      )}
                      <button
                        className="button button--quiet button--small"
                        type="button"
                        onClick={() =>
                          // No unarchive yet, so ask first
                          window.confirm(`${t('people.archiveConfirm')} « ${d.name} » ?`) &&
                          run(api(`/departments/${d.id}/archive`, { method: 'POST' }), t('people.deptArchived'))
                        }
                      >
                        {t('people.archive')}
                      </button>
                    </div>
                  )}
                </div>
              )}
              {limiting?.id === d.id && (
                <form className="panel section" onSubmit={limit}>
                  <label className="field">
                    {t('people.limitLabel')}
                    <input
                      type="number"
                      min={0}
                      max={1000}
                      autoFocus
                      value={limiting.value}
                      onChange={(e) => setLimiting({ id: d.id, value: e.target.value })}
                    />
                  </label>
                  <div className="actions actions--start">
                    <button className="button button--primary button--small" type="submit">
                      {t('people.save')}
                    </button>
                    <button className="button button--quiet button--small" type="button" onClick={() => setLimiting(null)}>
                      {t('leave.cancelEdit')}
                    </button>
                  </div>
                </form>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
