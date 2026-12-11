import { Navigate, Route, Routes } from 'react-router'
import ForgotPasswordPage from '../features/auth/ForgotPasswordPage.tsx'
import LoginPage from '../features/auth/LoginPage.tsx'
import SetPasswordPage from '../features/auth/SetPasswordPage.tsx'
import CalendarPage from '../features/calendar/CalendarPage.tsx'
import HomePage from '../features/dashboard/HomePage.tsx'
import PeoplePage from '../features/employees/PeoplePage.tsx'
import ProfilePage from '../features/employees/ProfilePage.tsx'
import ApprovalsPage from '../features/leave/ApprovalsPage.tsx'
import LeavePage from '../features/leave/LeavePage.tsx'
import RegisterPage from '../features/leave/RegisterPage.tsx'
import NotificationsPage from '../features/notifications/NotificationsPage.tsx'
import SettingsPage from '../features/settings/SettingsPage.tsx'
import Layout from './Layout.tsx'

// Signed-in pages live under Layout, which sends the user to /login when the API answers 401
export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/invitation" element={<SetPasswordPage kind="invitation" />} />
      <Route path="/reset-password" element={<SetPasswordPage kind="reset" />} />
      <Route element={<Layout />}>
        <Route path="/home" element={<HomePage />} />
        <Route path="/leave" element={<LeavePage />} />
        <Route path="/calendar" element={<CalendarPage />} />
        <Route path="/approvals" element={<ApprovalsPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/people" element={<PeoplePage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/profile" element={<ProfilePage />} />
      </Route>
      <Route path="*" element={<Navigate to="/home" replace />} />
    </Routes>
  )
}
