import { useEffect, useId, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Mail } from 'lucide-react'

import { ApiError } from '@/api/httpClient'
import LoginBackground from '@/components/auth/LoginBackground'
import PasswordInput from '@/components/auth/PasswordInput'
import { authFieldIconClass, authInputClass } from '@/components/auth/authStyles'
import logo from '@/assets/logo.png'
import { useAuth } from '@/context/AuthContext'
import { firstAllowedRoute } from '@/lib/permissions'
import { strings } from '@/lib/strings'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const MIN_PASSWORD_LENGTH = 6

interface LoginFormValues {
  email: string
  password: string
}

interface LoginErrors {
  email?: string
  password?: string
}

function validate({ email, password }: LoginFormValues): LoginErrors {
  const errors: LoginErrors = {}

  if (!email.trim()) errors.email = strings.auth.requiredEmail
  else if (!EMAIL_PATTERN.test(email.trim())) errors.email = strings.auth.invalidEmail

  if (!password) errors.password = strings.auth.requiredPassword
  else if (password.length < MIN_PASSWORD_LENGTH) errors.password = strings.auth.shortPassword

  return errors
}

/** Contenedor de página completa con el fondo decorativo y la columna centrada. */
function LoginShell({ children }: { children: ReactNode }) {
  return (
    <main className="relative flex min-h-screen w-full items-center justify-center overflow-hidden px-4 py-10">
      <LoginBackground />
      {children}
    </main>
  )
}

/** Pantalla de acceso (HU-01, RF-77) con el diseño del prototipo HelpDesk. */
export default function LoginPage() {
  const { user, status, login } = useAuth()
  const navigate = useNavigate()
  const emailId = useId()
  const passwordId = useId()
  const emailErrorId = useId()
  const passwordErrorId = useId()

  const [values, setValues] = useState<LoginFormValues>({ email: '', password: '' })
  const [fieldErrors, setFieldErrors] = useState<LoginErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (status === 'authenticated' && user) {
      // Tras el login, el router envía al usuario a su primera ruta permitida.
      navigate(firstAllowedRoute(user.role), { replace: true })
    }
  }, [status, user, navigate])

  if (status === 'loading') {
    return (
      <LoginShell>
        <p role="status" className="relative text-sm text-slate-300">
          {strings.auth.checkingSession}
        </p>
      </LoginShell>
    )
  }

  if (status === 'authenticated') return null

  function updateField(field: keyof LoginFormValues, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
    setFieldErrors((current) => (current[field] ? { ...current, [field]: undefined } : current))
    setFormError(null)
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)

    const errors = validate(values)
    setFieldErrors(errors)
    if (errors.email || errors.password) return

    setSubmitting(true)
    try {
      // Llamada real al backend mediante AuthContext (POST /api/auth/login).
      const authenticated = await login(values.email.trim(), values.password)
      navigate(firstAllowedRoute(authenticated.role), { replace: true })
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) {
        setFormError(strings.auth.invalidCredentials)
      } else if (cause instanceof ApiError) {
        setFormError(cause.detail)
      } else {
        setFormError(strings.auth.networkError)
      }
      setSubmitting(false)
    }
  }

  return (
    <LoginShell>
      <div className="relative flex w-full flex-col items-center text-center">
        <img
          src={logo}
          alt="HelpDesk"
          className="h-[90px] w-auto max-[600px]:h-[70px]"
        />

        <p className="mt-5 text-sm font-semibold uppercase tracking-[0.3em] text-[#2F5BFF]">
          {strings.app.name}
        </p>

        <h1 className="mt-3 text-[40px] font-bold leading-tight text-white max-[600px]:text-[30px]">
          {strings.auth.title}
        </h1>
        <p className="mt-2 text-base text-[#9FB0D6]">{strings.auth.subtitle}</p>

        <form
          noValidate
          onSubmit={handleSubmit}
          className="relative mt-8 w-[92%] max-w-[590px] animate-fade-up overflow-hidden rounded-3xl border border-white/60 bg-gradient-to-b from-white/95 to-[#EAF0FF]/90 p-9 text-left shadow-[0_24px_60px_rgba(2,11,45,0.45)] backdrop-blur-xl max-[600px]:p-6"
        >
          <div
            aria-hidden="true"
            className="absolute inset-x-0 top-0 h-1.5 bg-gradient-to-r from-[#5CC8FF] via-[#1E50FF] to-[#0B1F6B]"
          />

          {formError ? (
            <p
              role="alert"
              className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700"
            >
              {formError}
            </p>
          ) : null}

          <div>
            <label htmlFor={emailId} className="block text-sm font-semibold text-[#0B1F6B]">
              {strings.auth.email}
            </label>
            <div className="relative mt-2">
              <Mail aria-hidden="true" className={authFieldIconClass} />
              <input
                id={emailId}
                name="email"
                type="email"
                autoComplete="email"
                disabled={submitting}
                required
                aria-invalid={Boolean(fieldErrors.email)}
                aria-describedby={fieldErrors.email ? emailErrorId : undefined}
                value={values.email}
                onChange={(event) => updateField('email', event.target.value)}
                className={authInputClass}
              />
            </div>
            {fieldErrors.email ? (
              <p id={emailErrorId} role="alert" className="mt-1.5 text-sm text-red-600">
                {fieldErrors.email}
              </p>
            ) : null}
          </div>

          <div className="mt-5">
            <label htmlFor={passwordId} className="block text-sm font-semibold text-[#0B1F6B]">
              {strings.auth.password}
            </label>
            <div className="mt-2">
              <PasswordInput
                id={passwordId}
                value={values.password}
                disabled={submitting}
                invalid={Boolean(fieldErrors.password)}
                describedBy={fieldErrors.password ? passwordErrorId : undefined}
                onChange={(event) => updateField('password', event.target.value)}
              />
            </div>
            {fieldErrors.password ? (
              <p id={passwordErrorId} role="alert" className="mt-1.5 text-sm text-red-600">
                {fieldErrors.password}
              </p>
            ) : null}
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="mt-7 flex h-[52px] w-full items-center justify-center gap-2.5 rounded-xl bg-gradient-to-r from-[#1E50FF] to-[#0A3BFF] text-base font-semibold text-white shadow-[0_8px_20px_rgba(30,80,255,0.3)] transition hover:-translate-y-0.5 hover:from-[#0A3BFF] hover:to-[#0B1F6B] hover:shadow-[0_12px_28px_rgba(11,31,107,0.4)] focus:outline-none focus-visible:ring-4 focus-visible:ring-[#1E50FF]/30 disabled:cursor-not-allowed disabled:opacity-80 disabled:hover:translate-y-0 disabled:hover:shadow-[0_8px_20px_rgba(30,80,255,0.3)]"
          >
            {submitting ? (
              <span
                aria-hidden="true"
                className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
              />
            ) : null}
            {submitting ? strings.auth.submitting : strings.auth.submit}
          </button>
        </form>

        <p className="relative mt-6 text-sm text-[#9FB0D6]">
          {strings.auth.noAccount}{' '}
          <Link to="/register" className="font-semibold text-white underline-offset-4 hover:underline">
            {strings.auth.createAccount}
          </Link>
        </p>

        <p className="relative mt-4 text-xs text-[#7A8BB5]">
          {strings.app.name} {strings.app.version} · {strings.app.prototype}
        </p>
      </div>
    </LoginShell>
  )
}
