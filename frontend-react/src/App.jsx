import { BrowserRouter, Routes, Route, Link } from 'react-router-dom'
import UploadPage from './pages/UploadPage'
import JobPage from './pages/JobPage'

function Logo() {
  return (
    <Link to="/" className="topbar-logo">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14,2 14,8 20,8"/>
        <line x1="16" y1="13" x2="8" y2="13"/>
        <line x1="16" y1="17" x2="8" y2="17"/>
        <polyline points="10,9 9,9 8,9"/>
      </svg>
      RFP Intelligence
    </Link>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="page">
        <header className="topbar">
          <Logo />
          <span className="topbar-subtitle">AI-Powered Delivery Platform</span>
        </header>
        <Routes>
          <Route path="/" element={<UploadPage />} />
          <Route path="/job/:id" element={<JobPage />} />
        </Routes>
      </div>
    </BrowserRouter>
  )
}
