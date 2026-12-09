import { Navigate, Route, Routes } from 'react-router'
import LoginPage from '../features/auth/LoginPage.tsx'
import ProfilePage from '../features/employees/ProfilePage.tsx'
import ApprovalsPage from '../features/leave/ApprovalsPage.tsx'
import LeavePage from '../features/leave/LeavePage.tsx'
import Layout from './Layout.tsx'

// Signed-in pages live under Layout, which sends the user to /login when the API answers 401
export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<Layout />}>
        <Route path="/leave" element={<LeavePage />} />
        <Route path="/approvals" element={<ApprovalsPage />} />
        <Route path="/profile" element={<ProfilePage />} />
      </Route>
      <Route path="*" element={<Navigate to="/leave" replace />} />
    </Routes>
  )
}
