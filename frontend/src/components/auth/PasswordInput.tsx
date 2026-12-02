import { useState, type ChangeEvent } from 'react'
import { Eye, EyeOff, Lock } from 'lucide-react'

import { strings } from '@/lib/strings'

import { authFieldIconClass, authInputClass } from './authStyles'

interface PasswordInputProps {
  id: string
  value: string
  onChange: (event: ChangeEvent<HTMLInputElement>) => void
  disabled?: boolean
  invalid?: boolean
  describedBy?: string
  autoComplete?: string
  placeholder?: string
  onBlur?: () => void
}

/** Campo de contraseña con icono de candado y botón para mostrar u ocultar el texto. */
export default function PasswordInput({
  id,
  value,
  onChange,
  disabled,
  invalid,
  describedBy,
  autoComplete = 'current-password',
  placeholder,
  onBlur,
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false)
  const toggleLabel = visible
    ? strings.auth.hidePassword
    : strings.auth.showPassword

  return (
    <div className="relative">
      <Lock aria-hidden="true" className={authFieldIconClass} />
      <input
        id={id}
        name="password"
        type={visible ? 'text' : 'password'}
        autoComplete={autoComplete}
        placeholder={placeholder}
        disabled={disabled}
        required
        aria-invalid={invalid}
        aria-describedby={describedBy}
        value={value}
        onChange={onChange}
        onBlur={onBlur}
        className={`${authInputClass} pr-12`}
      />
      <button
        type="button"
        aria-label={toggleLabel}
        aria-controls={id}
        disabled={disabled}
        onClick={() => setVisible((current) => !current)}
        className="absolute right-2 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-lg text-[#6B7690] transition hover:bg-[#EAF0FF] hover:text-[#1E50FF] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1E50FF] disabled:opacity-60"
      >
        {visible ? (
          <EyeOff aria-hidden="true" className="h-5 w-5" />
        ) : (
          <Eye aria-hidden="true" className="h-5 w-5" />
        )}
      </button>
    </div>
  )
}
