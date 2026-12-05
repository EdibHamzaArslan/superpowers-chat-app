import { Route, Routes } from 'react-router-dom'
import Home from './auth/Home'
import LoginPage from './auth/LoginPage'
import RequireAuth from './auth/RequireAuth'
import SignupPage from './auth/SignupPage'
import SettingsPage from './settings/SettingsPage'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/signup" element={<SignupPage />} />
      <Route
        path="/"
        element={
          <RequireAuth>
            <Home />
          </RequireAuth>
        }
      />
      <Route
        path="/settings"
        element={
          <RequireAuth>
            <SettingsPage />
          </RequireAuth>
        }
      />
    </Routes>
  )
}
