import { useState, type FormEvent } from 'react'
import { TextField } from '../components/FormFields'
import { confirmPasswordReset, login, messageFromAuthError, register, requestPasswordReset } from './api'
import { clearAuthSession, saveAuthSession } from './session'
import { useToast } from '../components/Toast'
import { safeOperationError } from '../api/errors'

type AuthMode = 'login' | 'register'

function AuthFrame({ children }: { children: React.ReactNode }) {
  return <main className="auth-page">
    <section className="auth-brand-panel" aria-label="SellerOS introduction">
      <a className="auth-wordmark" href="/login">SellerOS</a>
      <div className="auth-brand-copy">
        <p className="eyebrow">SELLEROS WORKSPACE</p>
        <h1>Less busywork.<br />More clarity.</h1>
        <p>Manage your social-commerce records in one focused workspace, with the facts you need for confident day-to-day decisions.</p>
        <ul>
          <li>Organize products and orders</li>
          <li>Track stock and seller-entered expenses</li>
          <li>Review insights from recorded data</li>
        </ul>
      </div>
      <p className="auth-panel-footnote">A social-commerce decision-support prototype.</p>
    </section>
    <section className="auth-form-panel">{children}</section>
  </main>
}

function passwordError(password: string): string | undefined {
  if (password.length === 0) return 'Enter your password.'
  if (password.length < 12) return 'Use at least 12 characters.'
  if (/^\d+$/.test(password)) return 'Use letters or symbols with your password.'
  return undefined
}

export function AuthenticationPage({ mode: initialMode = 'login' }: { mode?: AuthMode }) {
  const toast = useToast()
  const [mode, setMode] = useState<AuthMode>(initialMode)
  const [email, setEmail] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [contactPhone, setContactPhone] = useState('')
  const [password, setPassword] = useState('')
  const [passwordConfirmation, setPasswordConfirmation] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [attempted, setAttempted] = useState(false)
  const checkedEmailError = !email.trim() ? 'Enter your email address.' : !/^\S+@\S+\.\S+$/.test(email) ? 'Enter a valid email address.' : undefined
  const checkedPasswordError = mode === 'register' ? passwordError(password) : password.length === 0 ? 'Enter your password.' : undefined
  const checkedConfirmationError = mode === 'register' && passwordConfirmation !== password ? 'Passwords do not match.' : undefined
  const emailError = attempted ? checkedEmailError : undefined
  const localPasswordError = attempted ? checkedPasswordError : undefined

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAttempted(true)
    if (checkedEmailError || checkedPasswordError || checkedConfirmationError) return
    setLoading(true)
    setSubmitError(null)
    try {
      const session = mode === 'login' ? await login(email, password) : await register(email, password, { display_name: displayName.trim(), contact_phone: contactPhone.trim() })
      saveAuthSession(session)
      toast.flash({ tone: 'success', title: mode === 'login' ? 'Signed in' : 'Account created', description: 'Continue to your authorized store workspace.' })
      // Both new and existing accounts pass through the authorized store gate.
      // It shows setup only when the account has no accessible store; otherwise
      // it confirms the current profile and offers the dashboard continuation.
      window.location.assign('/store/setup')
    } catch (error) {
      setSubmitError(messageFromAuthError(error))
      const feedback = safeOperationError(error, mode === 'login' ? 'sign in' : 'account creation')
      toast.error(feedback.title, feedback.description, { dedupeKey: `auth-${mode}-error` })
    } finally {
      setLoading(false)
    }
  }

  const title = mode === 'login' ? 'Welcome back' : 'Create your account'
  const description = mode === 'login'
    ? 'Sign in to access your SellerOS workspace.'
    : 'Create a seller account to begin setting up your workspace.'

  return <AuthFrame>
    <div className="auth-card">
      <div className="auth-card-heading"><p className="eyebrow">SELLER ACCESS</p><h2>{title}</h2><p>{description}</p></div>
      <div className="auth-mode" role="group" aria-label="Authentication action">
        <button className={mode === 'login' ? 'auth-mode-current' : ''} type="button" aria-pressed={mode === 'login'} onClick={() => { setMode('login'); setSubmitError(null); setAttempted(false) }}>Sign in</button>
        <button className={mode === 'register' ? 'auth-mode-current' : ''} type="button" aria-pressed={mode === 'register'} onClick={() => { setMode('register'); setSubmitError(null); setAttempted(false) }}>Create account</button>
      </div>
      {submitError ? <p className="auth-error" role="alert">{submitError}</p> : null}
      <form className="auth-form" onSubmit={submit} noValidate>
        {mode === 'register' ? <><TextField label="Your name" name="display-name" autoComplete="name" value={displayName} onChange={event => setDisplayName(event.target.value)} helpText="Optional seller name shown in your workspace." maxLength={120} /><TextField label="Seller contact phone" name="contact-phone" type="tel" autoComplete="tel" value={contactPhone} onChange={event => setContactPhone(event.target.value)} helpText="Optional; use a local or +880 format." maxLength={32} /></> : null}
        <TextField label="Email address" name="email" type="email" autoComplete="email" value={email} onChange={event => setEmail(event.target.value)} error={emailError} required />
        <div className="auth-password-row"><TextField label="Password" name="password" type={showPassword ? 'text' : 'password'} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={event => setPassword(event.target.value)} error={localPasswordError} helpText={mode === 'register' ? 'Use at least 12 characters. A numeric-only password is not accepted.' : undefined} required /><button className="table-action auth-password-toggle" type="button" onClick={() => setShowPassword(value => !value)} aria-pressed={showPassword}>{showPassword ? 'Hide' : 'Show'}</button></div>
        {mode === 'register' ? <TextField label="Confirm password" name="password-confirmation" type={showPassword ? 'text' : 'password'} autoComplete="new-password" value={passwordConfirmation} onChange={event => setPasswordConfirmation(event.target.value)} error={attempted ? checkedConfirmationError : undefined} required /> : null}
        <button className="button auth-submit" type="submit" disabled={loading}>{loading ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
      </form>
      <a className="auth-recovery-link" href="/forgot-password">Forgot your password?</a>
      <p className="auth-disclosure">SellerOS stores the access token only for this browser tab. Never share it or include it in screenshots.</p>
    </div>
  </AuthFrame>
}
export function PasswordRecoveryPage() {
  const toast = useToast()
  const [email, setEmail] = useState('')
  const [attempted, setAttempted] = useState(false)
  const [loading, setLoading] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [confirmation, setConfirmation] = useState<string | null>(null)
  const emailError = !email.trim() ? 'Enter your email address.' : !/^\S+@\S+\.\S+$/.test(email) ? 'Enter a valid email address.' : undefined

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAttempted(true)
    if (emailError) return
    setLoading(true)
    setSubmitError(null)
    try {
      setConfirmation(await requestPasswordReset(email))
      toast.success('Reset request received', 'If the account is eligible, the configured inbox will receive next steps.', { dedupeKey: 'password-reset-requested' })
    } catch (error) {
      setSubmitError(messageFromAuthError(error))
      const feedback = safeOperationError(error, 'password reset request')
      toast.error(feedback.title, feedback.description, { dedupeKey: 'password-reset-request-error' })
    } finally {
      setLoading(false)
    }
  }

  return <AuthFrame>
    <div className="auth-card">
      <div className="auth-card-heading"><p className="eyebrow">SELLER ACCESS</p><h2>Forgot your password?</h2><p>Enter your email address. If it is eligible for reset, SellerOS will send the next steps without revealing account status.</p></div>
      {confirmation ? <div className="auth-success" role="status"><p>{confirmation}</p><p>Check the configured email inbox or the local development mail output.</p></div> : <>
        {submitError ? <p className="auth-error" role="alert">{submitError}</p> : null}
        <form className="auth-form" onSubmit={submit} noValidate>
          <TextField label="Email address" name="email" type="email" autoComplete="email" value={email} onChange={event => setEmail(event.target.value)} error={attempted ? emailError : undefined} required />
          <button className="button auth-submit" type="submit" disabled={loading}>{loading ? 'Sending link…' : 'Send reset link'}</button>
        </form>
      </>}
      <a className="auth-recovery-link" href="/login">Back to sign in</a>
    </div>
  </AuthFrame>
}
export function PasswordResetPage() {
  const toast = useToast()
  const parameters = new URLSearchParams(window.location.search)
  const uid = parameters.get('uid')
  const token = parameters.get('token')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [attempted, setAttempted] = useState(false)
  const [loading, setLoading] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const passwordError = password.length < 12 ? 'Use at least 12 characters.' : undefined
  const confirmationError = confirmation !== password ? 'Passwords do not match.' : undefined

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAttempted(true)
    if (!uid || !token || passwordError || confirmationError) return
    setLoading(true)
    setSubmitError(null)
    try {
      const detail = await confirmPasswordReset(uid, token, password)
      clearAuthSession()
      setSuccess(detail)
      toast.success('Password updated', 'Existing browser sessions were signed out. Return to sign in.', { dedupeKey: 'password-reset-confirmed' })
    } catch (error) {
      setSubmitError(messageFromAuthError(error))
      const feedback = safeOperationError(error, 'password reset')
      toast.error(feedback.title, feedback.description, { dedupeKey: 'password-reset-confirm-error' })
    } finally {
      setLoading(false)
    }
  }

  return <AuthFrame>
    <div className="auth-card">
      <div className="auth-card-heading"><p className="eyebrow">SELLER ACCESS</p><h2>Set a new password</h2><p>Your new password will sign out existing SellerOS browser sessions.</p></div>
      {!uid || !token ? <div className="auth-error" role="alert">This password reset link is incomplete or invalid.</div> : success ? <div className="auth-success" role="status"><p>{success}</p></div> : <>
        {submitError ? <p className="auth-error" role="alert">{submitError}</p> : null}
        <form className="auth-form" onSubmit={submit} noValidate>
          <TextField label="New password" name="password" type="password" autoComplete="new-password" value={password} onChange={event => setPassword(event.target.value)} error={attempted ? passwordError : undefined} helpText="Use at least 12 characters. A numeric-only password is not accepted." required />
          <TextField label="Confirm new password" name="confirmation" type="password" autoComplete="new-password" value={confirmation} onChange={event => setConfirmation(event.target.value)} error={attempted ? confirmationError : undefined} required />
          <button className="button auth-submit" type="submit" disabled={loading}>{loading ? 'Resetting password…' : 'Reset password'}</button>
        </form>
      </>}
      <a className="auth-recovery-link" href="/login">Back to sign in</a>
    </div>
  </AuthFrame>
}
