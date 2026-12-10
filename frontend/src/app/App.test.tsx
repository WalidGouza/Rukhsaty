import { renderToString } from 'react-dom/server'
import { MemoryRouter } from 'react-router'
import { expect, test } from 'vitest'
import { ProfileCard } from '../features/employees/ProfilePage.tsx'
import { errorMessage } from '../shared/i18n.ts'
import App from './App.tsx'

function renderAt(path: string) {
  return renderToString(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

test('login page shows a French email and password form', () => {
  const html = renderAt('/login')
  expect(html).toContain('Connexion')
  expect(html).toContain('type="email"')
  expect(html).toContain('type="password"')
})

test('invitation, reset and forgotten-password pages open without signing in', () => {
  expect(renderAt('/invitation#token')).toContain('Choisissez un mot de passe')
  expect(renderAt('/reset-password#token')).toContain('Nouveau mot de passe')
  expect(renderAt('/forgot-password')).toContain('Recevoir un lien')
  expect(renderAt('/login')).toContain('/forgot-password')
})

test('profile card shows name, email, department, manager and roles', () => {
  const html = renderToString(
    <ProfileCard
      profile={{
        first_name: 'Rachid',
        last_name: 'Amrani',
        job_title: 'Responsable des opérations',
        email: 'manager@atlas-demo.example',
        department: 'Opérations',
        manager: 'Youssef Alaoui',
        roles: ['employee', 'manager'],
      }}
    />,
  )
  for (const text of ['Rachid', 'Amrani', 'manager@atlas-demo.example', 'Opérations', 'Youssef Alaoui', 'Salarié', 'Responsable']) {
    expect(html).toContain(text)
  }
})

test('profile card shows "Aucun" when job title, department and manager are missing', () => {
  const html = renderToString(
    <ProfileCard
      profile={{ first_name: 'A', last_name: 'B', job_title: null, email: 'a@b.example', department: null, manager: null, roles: [] }}
    />,
  )
  expect(html.match(/Aucun/g)).toHaveLength(4) // job title, department, manager, roles
})

test('API error codes map to French messages, unknown ones to a generic message', () => {
  expect(errorMessage('invalid_credentials')).toBe('Adresse e-mail ou mot de passe incorrect.')
  expect(errorMessage('something_new')).toBe(errorMessage(undefined))
})
