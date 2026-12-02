import { useEffect, useId, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Check, Eye, EyeOff, ShieldCheck } from 'lucide-react'

import { ApiError } from '@/api/httpClient'
import logo from '@/assets/logo.png'
import fondoHelpdesk from '@/assets/fondo-helpdesk.png'
import { useAuth } from '@/context/AuthContext'
import { firstAllowedRoute } from '@/lib/permissions'
import { strings } from '@/lib/strings'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const MIN_PASSWORD_LENGTH = 6
// Valores de demostración para el prototipo; el servidor valida las credenciales.
const DEMO_EMAIL = 'admin@empresa.com'
const DEMO_PASSWORD = '12345678'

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

const inputClass =
  'h-11 w-full rounded-[10px] border border-[#D1D5DB] bg-white px-3.5 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 hover:border-[#A5B4FC] focus:border-primary focus:ring-4 focus:ring-primary/15 disabled:opacity-70 aria-[invalid=true]:border-red-500'

/** Pantalla de acceso en dos mitades (RF-77). La autenticación real vive en AuthContext. */
export default function LoginPage() {
  const { user, status, login } = useAuth()
  const navigate = useNavigate()
  const emailId = useId()
  const passwordId = useId()
  const emailErrorId = useId()
  const passwordErrorId = useId()

  const [values, setValues] = useState<LoginFormValues>({
    email: DEMO_EMAIL,
    password: DEMO_PASSWORD,
  })
  const [fieldErrors, setFieldErrors] = useState<LoginErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [rememberMe, setRememberMe] = useState(true)

  useEffect(() => {
    if (status === 'authenticated' && user) {
      // Tras el login, el router envía al usuario a su primera ruta permitida.
      navigate(firstAllowedRoute(user.role), { replace: true })
    }
  }, [status, user, navigate])

  if (status === 'loading') {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#FAFAFC] px-4">
        <p role="status" className="text-sm text-slate-600">
          {strings.auth.checkingSession}
        </p>
      </main>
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

  const panel = strings.auth.panel

  return (
    <main
      className="flex min-h-screen w-full bg-cover bg-center bg-no-repeat"
      style={{ backgroundImage: `url(${fondoHelpdesk})` }}
    >
      <aside className="relative hidden overflow-hidden text-white min-[900px]:flex min-[900px]:w-[46%] min-[900px]:flex-col min-[900px]:justify-between min-[900px]:px-[52px] min-[900px]:py-10">
        <div className="relative z-10 flex items-center gap-3">
          <img src={logo} alt="HelpDesk" className="h-10 w-auto" />
          <span className="text-lg font-bold">
            <span className="text-white">Help</span>
            <span className="text-[#6EA8FF]">Desk</span>
          </span>
        </div>

        <div className="relative z-10 max-w-[420px]">
          <p className="text-[11px] font-bold uppercase tracking-[0.12em] text-[#8FB3FF]">
            {panel.eyebrow}
          </p>
          <h2 className="mt-3 text-[44px] font-extrabold leading-[1.1] tracking-[-0.02em] text-white">
            {panel.titleLine1}
            <br />
            {panel.titleLine2}
          </h2>
          <p className="mt-4 max-w-[420px] text-[15px] text-[#B9C4F5]">{panel.description}</p>
          <ul className="mt-7 space-y-3">
            {panel.benefits.map((benefit) => (
              <li key={benefit} className="flex items-center gap-3">
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-white/10">
                  <Check aria-hidden="true" className="h-4 w-4 text-white" />
                </span>
                <span className="text-[13px] text-white">{benefit}</span>
              </li>
            ))}
          </ul>
        </div>

        <figure className="relative z-10">
          <blockquote className="text-xs leading-relaxed text-[#C7D2F5]">{panel.testimonial}</blockquote>
          <figcaption className="mt-2 text-xs text-[#8C97C9]">{panel.testimonialAuthor}</figcaption>
        </figure>
      </aside>

      <section className="flex flex-1 flex-col items-center justify-center bg-[#FAFAFC]/85 px-6 py-10 backdrop-blur-sm">
        <img
          src={logo}
          alt=""
          aria-hidden="true"
          className="mb-6 h-12 w-auto min-[900px]:hidden"
        />

        <div className="w-full max-w-[360px]">
          <h1 className="text-center text-2xl font-bold text-[#111827]">{strings.auth.welcome}</h1>
          <p className="mt-1 text-center text-[13px] text-[#6B7280]">{strings.auth.subtitle}</p>

          <form noValidate onSubmit={handleSubmit} className="mt-7 space-y-4">
            {formError ? (
              <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {formError}
              </p>
            ) : null}

            <div>
              <label htmlFor={emailId} className="block text-[13px] font-semibold text-[#374151]">
                {strings.auth.email}
              </label>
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
                className={`${inputClass} mt-1.5`}
              />
              {fieldErrors.email ? (
                <p id={emailErrorId} role="alert" className="mt-1.5 text-xs text-red-600">
                  {fieldErrors.email}
                </p>
              ) : null}
            </div>

            <div>
              <label htmlFor={passwordId} className="block text-[13px] font-semibold text-[#374151]">
                {strings.auth.password}
              </label>
              <div className="relative mt-1.5">
                <input
                  id={passwordId}
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  disabled={submitting}
                  required
                  aria-invalid={Boolean(fieldErrors.password)}
                  aria-describedby={fieldErrors.password ? passwordErrorId : undefined}
                  value={values.password}
                  onChange={(event) => updateField('password', event.target.value)}
                  className={`${inputClass} pr-11`}
                />
                <button
                  type="button"
                  aria-label={showPassword ? strings.auth.hidePassword : strings.auth.showPassword}
                  aria-controls={passwordId}
                  aria-pressed={showPassword}
                  disabled={submitting}
                  onClick={() => setShowPassword((current) => !current)}
                  className="absolute right-2 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-[#6B7280] transition hover:text-primary focus:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-60"
                >
                  {showPassword ? (
                    <EyeOff aria-hidden="true" className="h-4 w-4" />
                  ) : (
                    <Eye aria-hidden="true" className="h-4 w-4" />
                  )}
                </button>
              </div>
              {fieldErrors.password ? (
                <p id={passwordErrorId} role="alert" className="mt-1.5 text-xs text-red-600">
                  {fieldErrors.password}
                </p>
              ) : null}
            </div>

            <div className="flex items-center justify-between text-xs">
              <label className="flex cursor-pointer items-center gap-2 text-[#374151]">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(event) => setRememberMe(event.target.checked)}
                  className="h-4 w-4 accent-primary"
                />
                {strings.auth.rememberMe}
              </label>
              {/* Enlace visual: la recuperación de contraseña no existe aún en el backend. */}
              <a
                href="#"
                onClick={(event) => event.preventDefault()}
                className="font-semibold text-primary hover:underline"
              >
                {strings.auth.forgotPassword}
              </a>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="flex h-11 w-full items-center justify-center gap-2 rounded-[10px] bg-primary text-sm font-semibold text-white shadow-[0_6px_16px_rgba(79,70,229,0.3)] transition hover:-translate-y-0.5 hover:bg-primary-hover hover:shadow-[0_10px_22px_rgba(67,56,202,0.35)] focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 disabled:cursor-not-allowed disabled:opacity-80 disabled:hover:translate-y-0"
            >
              {submitting ? (
                <span
                  aria-hidden="true"
                  className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
                />
              ) : (
                <ArrowRight aria-hidden="true" className="h-4 w-4" />
              )}
              {submitting ? strings.auth.submitting : strings.auth.submit}
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-[#6B7280]">
            {strings.auth.noAccount}{' '}
            <Link to="/register" className="font-semibold text-primary hover:underline">
              {strings.auth.createAccount}
            </Link>
          </p>

          <div className="my-6 h-px bg-[#E5E7EB]" />

          <p className="flex items-center justify-center gap-1.5 text-[11px] text-[#9CA3AF]">
            <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
            {strings.auth.demoNotice}
          </p>
        </div>
      </section>
    </main>
  )
}
