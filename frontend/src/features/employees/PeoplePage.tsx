import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useSession } from '../../app/session.ts'
import { api } from '../../shared/api.ts'
import { formatDate, t } from '../../shared/i18n.ts'

export type Department = { id: string; name: string; archived: boolean }

export type EmployeeRecord = {
  id: string
  first_name: string
  last_name: string
  job_title: string | null
  department_id: string | null
  manager_id: string | null
  hire_date: string
  status: string
  email: string | null
}

type Notice = { text: string; error?: boolean } | null

/** HR and Admin: departments and employee records (RUK-25). The API enforces every rule. */
export default function PeoplePage() {
  const { failure } = useSession()
  const [departments, setDepartments] = useState<Department[] | null>(null)
  const [people, setPeople] = useState<EmployeeRecord[] | null>(null)
  const [editing, setEditing] = useState<EmployeeRecord | null>(null)
  const [formKey, setFormKey] = useState(0)
  const [query, setQuery] = useState('')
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

  function done(text: string) {
    setEditing(null)
    setFormKey((k) => k + 1)
    say(text)
    reload()
  }

  return (
    <div className="stack">
      <h1 className="title">{t('people.title')}</h1>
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

      <section aria-labelledby="employees" className="stack stack--tight">
        <div className="section-head">
          <h2 id="employees" className="section-title">
            {t('people.employees')}
          </h2>
        </div>
        <div className="filters filters--wrap">
          <input
            type="search"
            aria-label={t('home.search')}
            placeholder={t('home.search')}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        {!shown ? (
          <p className="muted">{t('common.loading')}</p>
        ) : shown.length === 0 ? (
          <p className="muted">{t('home.nobodyFound')}</p>
        ) : (
          <ul className="people">
            {shown.map((p) => {
              const manager = p.manager_id ? byId.get(p.manager_id) : undefined
              return (
                <li key={p.id} className={`card card--compact person${p.status !== 'active' ? ' person--inactive' : ''}`}>
                  <div className="person__head">
                    <div className="person__who">
                      <p className="request__type">
                        {p.first_name} {p.last_name}
                      </p>
                      <p className="muted small">
                        {[p.job_title, p.department_id && deptName.get(p.department_id)].filter(Boolean).join(' · ') ||
                          t('profile.none')}
                      </p>
                      <p className="muted small">
                        {manager ? `${t('profile.manager')} : ${manager.first_name} ${manager.last_name} · ` : ''}
                        {t('people.hired')} {formatDate(p.hire_date)}
                      </p>
                      {p.email && <p className="muted small">{p.email}</p>}
                    </div>
                    {p.status !== 'active' && <span className="status status--deactivated">{t('home.deactivated')}</span>}
                  </div>
                  <div className="actions actions--small">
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
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </section>

      <Departments departments={departments} onChanged={(text) => (say(text), reload())} />
    </div>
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
    <form id="employee-form" className="card stack stack--tight" onSubmit={onSubmit} aria-labelledby="employee-form-title">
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
          <span id="email-hint" className="muted small">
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
  const { failure } = useSession()
  const [error, setError] = useState<string | null>(null)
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

  return (
    <section aria-labelledby="departments" className="stack stack--tight">
      <h2 id="departments" className="section-title">
        {t('people.departments')}
      </h2>
      <form className="filters filters--wrap" onSubmit={create}>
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
        <p className="muted">{t('common.loading')}</p>
      ) : departments.length === 0 ? (
        <p className="muted">{t('people.noDepts')}</p>
      ) : (
        <ul className="list">
          {departments.map((d) => (
            <li key={d.id} className={`card card--compact dept${d.archived ? ' person--inactive' : ''}`}>
              {renaming?.id === d.id ? (
                <form className="filters filters--wrap" onSubmit={rename}>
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
                <div className="person__head">
                  <p className="request__type person__who">{d.name}</p>
                  {d.archived ? (
                    <span className="status status--deactivated">{t('people.archived')}</span>
                  ) : (
                    <div className="actions actions--small">
                      <button
                        className="button button--secondary button--small"
                        type="button"
                        onClick={() => setRenaming({ id: d.id, name: d.name })}
                      >
                        {t('people.rename')}
                      </button>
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
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
