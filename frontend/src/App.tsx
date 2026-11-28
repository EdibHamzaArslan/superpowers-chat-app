import { Route, Routes } from 'react-router-dom'

export default function App() {
  return (
    <Routes>
      <Route
        path="/"
        element={<h1 className="p-8 text-3xl font-bold">AI Chat</h1>}
      />
    </Routes>
  )
}
