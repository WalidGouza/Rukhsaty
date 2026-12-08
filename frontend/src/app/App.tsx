import { Navigate, Route, Routes } from 'react-router'
import LoginPage from '../features/auth/LoginPage.tsx'
import ProfilePage from '../features/employees/ProfilePage.tsx'

// Pages that need a session send the user to /login when the API answers 401
export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/profile" element={<ProfilePage />} />
      <Route path="*" element={<Navigate to="/profile" replace />} />
    </Routes>
  )
}
