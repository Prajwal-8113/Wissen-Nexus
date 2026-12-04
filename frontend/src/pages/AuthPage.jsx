import { useState } from 'react'
import { Link } from 'react-router-dom'
import './AuthPage.css'

function AuthPage({ mode, adminRoute = false, message, messageType, showSignupSuccess, createdUsername, onDismissMessage, onEnterDashboard }) {
  const isSignup = mode === 'signup'
  const [showPassword, setShowPassword] = useState(false)

  return (
    <main className="nexus-auth-page">
      <header className="nexus-auth-header">
        <Link className="nexus-auth-brand" to="/home" aria-label="Nexus Telemetry home">
          <span className="nexus-auth-brand-icon" aria-hidden="true">✣</span>
          <span><strong>NEXUS</strong><small>TELEMETRY</small></span>
        </Link>
        <Link className="nexus-auth-home-link" to="/home">Back to home</Link>
      </header>

      <section className="nexus-auth-card" aria-labelledby="auth-title">
        <div className="nexus-auth-card-brand" aria-hidden="true"><span>✣</span></div>
        <p className="nexus-auth-eyebrow">{adminRoute ? 'ADMINISTRATOR ACCESS' : 'SECURE WORKSPACE ACCESS'}</p>
        <h1 id="auth-title">{isSignup ? 'Create your account' : 'Sign in to Nexus'}</h1>
        <p className="nexus-auth-description">
          {adminRoute
            ? 'Sign in with your Nexus account. Administrator access is determined by your assigned account role.'
            : isSignup
              ? 'Create an account to connect monitoring sources and review your telemetry.'
              : 'Use your Nexus account to continue to your monitoring workspace.'}
        </p>

        {showSignupSuccess && !isSignup && (
          <div className="nexus-auth-notice success" role="status">
            <span>Your account for <strong>{createdUsername}</strong> is ready. Sign in to continue.</span>
            <button type="button" onClick={onDismissMessage} aria-label="Dismiss account created message">×</button>
          </div>
        )}
        {message && (
          <div className={`nexus-auth-notice ${messageType === 'success' ? 'success' : 'error'}`} role="alert">
            <span>{message}</span>
            <button type="button" onClick={onDismissMessage} aria-label="Dismiss message">×</button>
          </div>
        )}

        <form className="nexus-auth-form" onSubmit={onEnterDashboard}>
          <label htmlFor="nexus-username">Username</label>
          <input id="nexus-username" name="username" type="text" autoComplete="username" placeholder="Enter your username" required />

          <div className="nexus-auth-password-label">
            <label htmlFor="nexus-password">Password</label>
            <span>{isSignup ? 'At least 12 characters' : 'Protected account access'}</span>
          </div>
          <div className="nexus-auth-password-field">
            <input id="nexus-password" name="password" type={showPassword ? 'text' : 'password'} autoComplete={isSignup ? 'new-password' : 'current-password'} placeholder="Enter your password" minLength={isSignup ? 12 : undefined} required />
            <button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? 'Hide password' : 'Show password'}>
              {showPassword ? 'Hide' : 'Show'}
            </button>
          </div>

          <button type="submit" className="nexus-auth-submit">
            {isSignup ? 'Create account' : 'Sign in to console'} <span aria-hidden="true">→</span>
          </button>
        </form>

        <div className="nexus-auth-divider"><span>ACCOUNT SECURITY</span></div>
        <div className="nexus-auth-security">
          <span className="nexus-auth-security-mark" aria-hidden="true">✓</span>
          <p>Your password is verified by Nexus. Workspace permissions follow your account role.</p>
        </div>

        <p className="nexus-auth-switch">
          {isSignup ? 'Already have an account?' : 'New to Nexus?'}{' '}
          <Link to={isSignup ? '/signin' : '/signup'} onClick={onDismissMessage}>{isSignup ? 'Sign in' : 'Create an account'}</Link>
        </p>
      </section>

      <footer className="nexus-auth-footer">
        <span>Site24x7 monitoring is available after you connect a source.</span>
        <span>Credentials are encrypted by the backend.</span>
      </footer>
    </main>
  )
}

export default AuthPage