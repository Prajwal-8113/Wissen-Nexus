import { useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import './App.css'
import './dashboard-theme.css'
import { signIn, signUp } from './features/auth/authService.js'
import { API_BASE_URL, apiFetch, readApiResponse } from './shared/services/api.js'
import { clearStoredSession, getStoredSession, storeSession } from './features/auth/session.js'
import LandingPage from './pages/LandingPage.jsx'
import AuthPage from './pages/AuthPage.jsx'
import DashboardPage from './features/dashboard/DashboardPage.jsx'
import AdminAccessPage from './pages/AdminAccessPage.jsx'

function App() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const mode = pathname === '/signup' ? 'signup' : 'signin'
  const [currentUser, setCurrentUser] = useState(getStoredSession())
  const [sessionReady, setSessionReady] = useState(false)
  const isAuthenticated = Boolean(currentUser)
  const isAdmin = Boolean(currentUser?.isAdmin)
  const [message, setMessage] = useState('')
  const [messageType, setMessageType] = useState('error')
  const [showSignupSuccess, setShowSignupSuccess] = useState(false)
  const [createdUsername, setCreatedUsername] = useState('')

  useEffect(() => {
    let active = true
    apiFetch(`${API_BASE_URL}/api/me`)
      .then(readApiResponse)
      .then((user) => {
        if (!active) return
        if (user.uniqueID && user.username) {
          storeSession(user)
          setCurrentUser(user)
        } else {
          clearStoredSession()
          setCurrentUser(null)
        }
      })
      .catch(() => {
        if (active) {
          clearStoredSession()
          setCurrentUser(null)
        }
      })
      .finally(() => { if (active) setSessionReady(true) })
    return () => { active = false }
  }, [])

  const openAuth = (nextMode) => {
    navigate(nextMode === 'signup' ? '/signup' : '/signin')
    setMessage('')
    setMessageType('error')
    setShowSignupSuccess(false)
  }

  const handleLogout = async () => {
    try {
      const response = await apiFetch(`${API_BASE_URL}/api/logout`, { method: 'POST' })
      if (!response.ok) throw new Error('Sign out could not be completed. Please try again.')
    } catch (error) {
      setMessage(error.message || 'Sign out could not be completed. Please try again.')
      setMessageType('error')
      return
    }
    clearStoredSession()
    setCurrentUser(null)
    navigate('/home')
    setMessage('')
    setMessageType('error')
    setShowSignupSuccess(false)
  }

  const handleAuthSubmit = async (event) => {
    event.preventDefault()
    const form = event.currentTarget
    const username = form.elements.username.value.trim()
    const password = form.elements.password.value

    if (!username || !password) {
      setMessage('Please enter both a username and password.')
      setMessageType('error')
      return
    }

    if (mode === 'signup') {
      try {
        const { ok, data } = await signUp(username, password)

        if (!ok) {
          setMessage(data.message || 'Unable to create account right now.')
          setMessageType('error')
          return
        }

        setCreatedUsername(data.username || username)
        setShowSignupSuccess(true)
        navigate('/signin')
        form.reset()
      } catch {
        setMessage('Database API is not running. Please start the Python backend and try again.')
        setMessageType('error')
      }
      return
    }

    try {
      const { ok, data } = await signIn(username, password)

      if (!ok) {
        setMessage(data.message || 'Unable to sign in right now.')
        setMessageType('error')
        return
      }

      const signedInUser = {
        uniqueID: data.uniqueID,
        username: data.username,
        isAdmin: Boolean(data.isAdmin),
      }
      storeSession(signedInUser)
      setCurrentUser(signedInUser)
      setMessage('')
      setMessageType('error')
      navigate(signedInUser.isAdmin ? '/admin' : '/dashboard')
    } catch {
      setMessage('Database API is not running. Please start the Python backend and try again.')
      setMessageType('error')
      return
    }
  }

  const renderLandingPage = () => <LandingPage onOpenAuth={openAuth} />

  const renderAuthPage = (authMode) => {
    if (!sessionReady) return null
    if (isAuthenticated) return <Navigate to={isAdmin ? "/admin" : "/dashboard"} replace />
    return (
      <AuthPage
        mode={authMode}
        adminRoute={pathname === '/admin/login'}
        message={message}
        messageType={messageType}
        showSignupSuccess={showSignupSuccess}
        createdUsername={createdUsername}
        onDismissMessage={() => {
          setMessage('')
          setShowSignupSuccess(false)
          setCreatedUsername('')
        }}
        onEnterDashboard={handleAuthSubmit}
      />
    )
  }

  const renderPublicRoute = () => {
    if (!sessionReady) return null
    if (isAuthenticated) return <Navigate to={isAdmin ? "/admin" : "/dashboard"} replace />
    return renderLandingPage()
  }

  return (
    <Routes>
      <Route
        path="/"
        element={!sessionReady ? null : <Navigate to={isAuthenticated ? (isAdmin ? "/admin" : "/dashboard") : "/home"} replace />}
      />
      <Route path="/home" element={renderPublicRoute()} />
      <Route path="/signin" element={renderAuthPage("signin")} />
      <Route path="/signup" element={renderAuthPage("signup")} />
      <Route path="/admin/login" element={renderAuthPage("signin")} />
      <Route
        path="/admin/*"
        element={!sessionReady ? null : isAuthenticated && isAdmin ? <AdminAccessPage onLogout={handleLogout} /> : isAuthenticated ? <Navigate to="/dashboard" replace /> : <Navigate to="/admin/login" replace />}
      />
      <Route
        path="/dashboard/*"
        element={!sessionReady ? null : isAuthenticated ? isAdmin ? <Navigate to="/admin" replace /> : <DashboardPage onLogout={handleLogout} /> : <Navigate to="/signin" replace />}
      />
      <Route
        path="*"
        element={!sessionReady ? null : <Navigate to={isAuthenticated ? (isAdmin ? "/admin" : "/dashboard") : "/home"} replace />}
      />
    </Routes>
  )
}

export default App



