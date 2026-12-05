import { Route, Routes } from 'react-router-dom'
import LoginPage from './auth/LoginPage'
import RequireAuth from './auth/RequireAuth'
import SignupPage from './auth/SignupPage'
import ChatPage from './chat/ChatPage'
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
            <ChatPage />
          </RequireAuth>
        }
      />
      <Route
        path="/c/:chatId"
        element={
          <RequireAuth>
            <ChatPage />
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
