import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, ChevronDown, Mail, User } from 'lucide-react'

import { authApi } from '@/api/auth.api'
import { ApiError } from '@/api/httpClient'
import LoginBackground from '@/components/auth/LoginBackground'
import PasswordInput from '@/components/auth/PasswordInput'
import { authFieldIconClass, authInputClass } from '@/components/auth/authStyles'
import logo from '@/assets/logo.png'
import { strings } from '@/lib/strings'
import type {
  RegisterErrors,
  RegisterFormValues,
  RegisterRequest,
  RequestableRole,
} from '@/types/auth'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
// Mismas reglas que el servidor (RF-3); el backend siempre valida de nuevo.
const NAME_MIN_LENGTH = 2
const NAME_MAX_LENGTH = 100
const EMAIL_MAX_LENGTH = 254
const PASSWORD_MIN_LENGTH = 8
const PASSWORD_MAX_LENGTH = 128

type RegisterField = 'name' | 'email' | 'password'
const FIELD_ORDER: readonly RegisterField[] = ['name', 'email', 'password']

const selectClass =
  'h-[54px] w-full appearance-none rounded-xl border border-[#D5DBE8] bg-[#F5F7FB] pl-4 pr-10 text-[15px] text-[#0B1F6B] outline-none transition hover:border-[#A9BCEB] focus:border-[#1E50FF] focus:bg-white focus:shadow-[0_0_0_4px_rgba(30,80,255,0.15)] disabled:opacity-70'

function validateField(field: RegisterField, values: RegisterFormValues): string | undefined {
  if (field === 'name') {
    const name = values.name.trim()
    if (!name) return strings.register.requiredName
    if (name.length < NAME_MIN_LENGTH || name.length > NAME_MAX_LENGTH) {
      return strings.register.nameLength
    }
    return undefined
  }

  if (field === 'email') {
    const email = values.email.trim()
    if (!email) return strings.auth.requiredEmail
    if (email.length > EMAIL_MAX_LENGTH || !EMAIL_PATTERN.test(email)) {
      return strings.auth.invalidEmail
    }
    return undefined
  }

  if (!values.password) return strings.auth.requiredPassword
  if (values.password.length < PASSWORD_MIN_LENGTH) return strings.register.shortPassword
  if (values.password.length > PASSWORD_MAX_LENGTH) return strings.register.longPassword
  return undefined
}

function validate(values: RegisterFormValues): RegisterErrors {
  return {
    name: validateField('name', values),
    email: validateField('email', values),
    password: validateField('password', values),
  }
}

/** Contenedor de página completa con el fondo decorativo; permite scroll en pantallas bajas. */
function RegisterShell({ children }: { children: ReactNode }) {
  return (
    <main className="relative flex min-h-screen w-full items-center justify-center overflow-y-auto px-4 py-10">
      <LoginBackground />
      {children}
    </main>
  )
}

/** Alta de cuenta (RF-1). Siempre crea un cliente; una solicitud de técnico queda pendiente. */
export default function RegisterPage() {
  const nameId = useId()
  const emailId = useId()
  const roleId = useId()
  const passwordId = useId()
  const nameErrorId = useId()
  const emailErrorId = useId()
  const passwordErrorId = useId()
  const passwordHelpId = useId()
  const roleHelpId = useId()

  const [values, setValues] = useState<RegisterFormValues>({
    name: '',
    email: '',
    password: '',
    role: 'cliente',
  })
  const [fieldErrors, setFieldErrors] = useState<RegisterErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [registeredRole, setRegisteredRole] = useState<RequestableRole | null>(null)

  const fieldIds: Record<RegisterField, string> = {
    name: nameId,
    email: emailId,
    password: passwordId,
  }

  function updateField(field: RegisterField, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
    setFieldErrors((current) => (current[field] ? { ...current, [field]: undefined } : current))
    setFormError(null)
  }

  function updateRole(role: RequestableRole) {
    setValues((current) => ({ ...current, role }))
    setFormError(null)
  }

  function checkField(field: RegisterField) {
    setFieldErrors((current) => ({ ...current, [field]: validateField(field, values) }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)

    const errors = validate(values)
    setFieldErrors(errors)
    const firstInvalid = FIELD_ORDER.find((field) => errors[field])
    if (firstInvalid) {
      document.getElementById(fieldIds[firstInvalid])?.focus()
      return
    }

    const request: RegisterRequest = {
      name: values.name.trim(),
      email: values.email.trim(),
      password: values.password,
      role: values.role,
    }

    setSubmitting(true)
    try {
      await authApi.register(request)
      setRegisteredRole(values.role)
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 409) {
        setFieldErrors((current) => ({ ...current, email: strings.register.emailExists }))
      } else if (cause instanceof ApiError && cause.status === 422) {
        setFormError(cause.detail)
      } else {
        setFormError(strings.register.genericError)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <RegisterShell>
      <div className="relative flex w-full flex-col items-center text-center">
        <img src={logo} alt="HelpDesk" className="h-[90px] w-auto max-[600px]:h-[70px]" />

        <p className="mt-5 text-sm font-semibold uppercase tracking-[0.3em] text-[#2F5BFF]">
          {strings.app.name}
        </p>

        <h1 className="mt-3 text-[40px] font-bold leading-tight text-white max-[600px]:text-[30px]">
          {strings.register.title}
        </h1>
        <p className="mt-2 text-base text-[#9FB0D6]">{strings.register.subtitle}</p>

        <div className="relative mt-8 w-[92%] max-w-[590px] animate-fade-up overflow-hidden rounded-3xl border border-white/60 bg-gradient-to-b from-white/95 to-[#EAF0FF]/90 p-9 text-left shadow-[0_24px_60px_rgba(2,11,45,0.45)] backdrop-blur-xl max-[600px]:p-6">
          <div
            aria-hidden="true"
            className="absolute inset-x-0 top-0 h-1.5 bg-gradient-to-r from-[#5CC8FF] via-[#1E50FF] to-[#0B1F6B]"
          />

          {registeredRole ? (
            <div className="space-y-6 text-center">
              <p
                role="status"
                className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
              >
                {registeredRole === 'tecnico'
                  ? strings.register.successTechnicianMessage
                  : strings.register.successMessage}
              </p>
              <Link
                to="/login"
                className="flex h-[52px] w-full items-center justify-center rounded-xl bg-gradient-to-r from-[#1E50FF] to-[#0A3BFF] text-base font-semibold text-white shadow-[0_8px_20px_rgba(30,80,255,0.3)] transition hover:-translate-y-0.5 hover:from-[#0A3BFF] hover:to-[#0B1F6B] focus:outline-none focus-visible:ring-4 focus-visible:ring-[#1E50FF]/30"
              >
                {strings.register.goToLogin}
              </Link>
            </div>
          ) : (
            <form noValidate onSubmit={handleSubmit} className="space-y-0">
              {formError ? (
                <p
                  role="alert"
                  className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700"
                >
                  {formError}
                </p>
              ) : null}

              <div>
                <label htmlFor={nameId} className="block text-sm font-semibold text-[#0B1F6B]">
                  {strings.register.name}
                </label>
                <div className="relative mt-2">
                  <User aria-hidden="true" className={authFieldIconClass} />
                  <input
                    id={nameId}
                    name="name"
                    type="text"
                    autoComplete="name"
                    placeholder={strings.register.namePlaceholder}
                    disabled={submitting}
                    required
                    aria-invalid={Boolean(fieldErrors.name)}
                    aria-describedby={fieldErrors.name ? nameErrorId : undefined}
                    value={values.name}
                    onChange={(event) => updateField('name', event.target.value)}
                    onBlur={() => checkField('name')}
                    className={authInputClass}
                  />
                </div>
                {fieldErrors.name ? (
                  <p id={nameErrorId} role="alert" className="mt-1.5 text-sm text-red-600">
                    {fieldErrors.name}
                  </p>
                ) : null}
              </div>

              <div className="mt-5">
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
                    placeholder={strings.register.emailPlaceholder}
                    disabled={submitting}
                    required
                    aria-invalid={Boolean(fieldErrors.email)}
                    aria-describedby={fieldErrors.email ? emailErrorId : undefined}
                    value={values.email}
                    onChange={(event) => updateField('email', event.target.value)}
                    onBlur={() => checkField('email')}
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
                <label htmlFor={roleId} className="block text-sm font-semibold text-[#0B1F6B]">
                  {strings.register.role}
                </label>
                <div className="relative mt-2">
                  <select
                    id={roleId}
                    name="role"
                    disabled={submitting}
                    aria-describedby={roleHelpId}
                    value={values.role}
                    onChange={(event) =>
                      updateRole(event.target.value === 'tecnico' ? 'tecnico' : 'cliente')
                    }
                    className={selectClass}
                  >
                    <option value="cliente">{strings.register.roleClient}</option>
                    <option value="tecnico">{strings.register.roleTechnician}</option>
                  </select>
                  <ChevronDown
                    aria-hidden="true"
                    className="pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6B7690]"
                  />
                </div>
                <p id={roleHelpId} className="mt-1.5 text-xs text-[#6B7690]">
                  {strings.register.roleNote}
                </p>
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
                    describedBy={fieldErrors.password ? passwordErrorId : passwordHelpId}
                    autoComplete="new-password"
                    placeholder={strings.register.passwordPlaceholder}
                    onChange={(event) => updateField('password', event.target.value)}
                    onBlur={() => checkField('password')}
                  />
                </div>
                {fieldErrors.password ? (
                  <p id={passwordErrorId} role="alert" className="mt-1.5 text-sm text-red-600">
                    {fieldErrors.password}
                  </p>
                ) : (
                  <p id={passwordHelpId} className="mt-1.5 text-xs text-[#6B7690]">
                    {strings.register.passwordHelp}
                  </p>
                )}
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="mt-6 flex h-[52px] w-full items-center justify-center gap-2.5 rounded-xl bg-gradient-to-r from-[#1E50FF] to-[#0A3BFF] text-base font-semibold text-white shadow-[0_8px_20px_rgba(30,80,255,0.3)] transition hover:-translate-y-0.5 hover:from-[#0A3BFF] hover:to-[#0B1F6B] hover:shadow-[0_12px_28px_rgba(11,31,107,0.4)] focus:outline-none focus-visible:ring-4 focus-visible:ring-[#1E50FF]/30 disabled:cursor-not-allowed disabled:opacity-80 disabled:hover:translate-y-0 disabled:hover:shadow-[0_8px_20px_rgba(30,80,255,0.3)]"
              >
                {submitting ? (
                  <span
                    aria-hidden="true"
                    className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white"
                  />
                ) : (
                  <ArrowRight aria-hidden="true" className="h-5 w-5" />
                )}
                {submitting ? strings.register.submitting : strings.register.submit}
              </button>

              <p className="mt-6 text-center text-sm text-slate-600">
                {strings.register.hasAccount}{' '}
                <Link to="/login" className="font-semibold text-[#1E50FF] underline-offset-4 hover:underline">
                  {strings.register.goToLogin}
                </Link>
              </p>
            </form>
          )}
        </div>

        <p className="relative mt-6 text-xs text-[#7A8BB5]">
          {strings.app.name} {strings.app.version} · {strings.app.prototype}
        </p>
      </div>
    </RegisterShell>
  )
}
