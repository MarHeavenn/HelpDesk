import type { CSSProperties } from 'react'

import logo from '@/assets/logo.png'

interface TicketShapeProps {
  className: string
  tilt: number
}

/** Silueta semitransparente de ticket con muescas laterales y tres líneas de texto. */
function TicketShape({ className, tilt }: TicketShapeProps) {
  const style = { '--tilt': `${tilt}deg` } as CSSProperties

  return (
    <div
      style={style}
      className={`absolute animate-float motion-reduce:animate-none ${className}`}
    >
      <svg viewBox="0 0 150 62" className="h-auto w-full" fill="none">
        <path
          d="M10 0H140Q150 0 150 10V22A9 9 0 0 0 150 40V52Q150 62 140 62H10Q0 62 0 52V40A9 9 0 0 0 0 22V10Q0 0 10 0Z"
          fill="rgba(120,170,255,0.07)"
          stroke="rgba(90,150,255,0.3)"
        />
        <rect x="22" y="14" width="78" height="5" rx="2.5" fill="rgba(120,170,255,0.25)" />
        <rect x="22" y="28" width="62" height="5" rx="2.5" fill="rgba(120,170,255,0.25)" />
        <rect x="22" y="42" width="44" height="5" rx="2.5" fill="rgba(120,170,255,0.25)" />
      </svg>
    </div>
  )
}

/** Fondo decorativo del login: ondas, circuitos, tickets y logo difuminado. Solo visual. */
export default function LoginBackground({
  className = 'fixed inset-0 -z-10',
}: {
  className?: string
}) {
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none overflow-hidden bg-[#020B2D] ${className}`}
    >
      <svg
        className="absolute -left-28 -top-28 h-[520px] w-[620px]"
        viewBox="0 0 620 520"
      >
        <defs>
          <linearGradient id="login-wave-a" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#0A3BFF" />
            <stop offset="1" stopColor="#0B1F6B" />
          </linearGradient>
        </defs>
        <path
          d="M0 0H620V40C540 70 500 140 420 170C320 205 250 140 170 190C90 240 40 330 0 300Z"
          fill="url(#login-wave-a)"
          opacity="0.55"
        />
      </svg>

      <svg
        className="absolute -bottom-32 -right-28 h-[520px] w-[640px]"
        viewBox="0 0 640 520"
      >
        <defs>
          <linearGradient id="login-wave-b" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#0A3BFF" />
            <stop offset="1" stopColor="#0B1F6B" />
          </linearGradient>
        </defs>
        <path
          d="M640 520H0V470C90 430 130 360 220 340C320 318 390 390 480 350C560 315 600 240 640 210Z"
          fill="url(#login-wave-b)"
          opacity="0.55"
        />
      </svg>

      <svg
        className="absolute inset-0 h-full w-full"
        viewBox="0 0 1440 900"
        preserveAspectRatio="xMidYMid slice"
        fill="none"
        stroke="#1E50FF"
        strokeOpacity="0.35"
        strokeWidth="1"
      >
        <path d="M0 180H260L300 220H520" />
        <path d="M1440 120H1100L1060 160H880L860 180" />
        <path d="M0 700H340L380 660H620" />
        <path d="M1440 640H1180L1140 680H980L960 700H760" />
        {[
          [260, 180],
          [520, 220],
          [1100, 120],
          [880, 160],
          [340, 700],
          [620, 660],
          [1180, 640],
          [760, 700],
        ].map(([cx, cy]) => (
          <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r="3" fill="#5CC8FF" stroke="none" />
        ))}
      </svg>

      <TicketShape className="left-[6%] top-[12%] w-[150px]" tilt={-12} />
      <TicketShape className="left-[18%] top-[70%] hidden w-[120px] sm:block" tilt={8} />
      <TicketShape className="right-[30%] top-[8%] w-[130px]" tilt={10} />
      <TicketShape className="bottom-[10%] right-[8%] w-[160px]" tilt={-6} />
      <TicketShape className="left-[3%] top-[45%] hidden w-[110px] sm:block" tilt={4} />

      <img
        src={logo}
        alt=""
        className="absolute -right-[14%] top-1/2 hidden w-[62vw] max-w-[860px] -translate-y-1/2 opacity-25 min-[900px]:block"
      />
    </div>
  )
}
