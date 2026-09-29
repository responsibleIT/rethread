import type { ScreenState } from '../../shared/api/types'

type Level = ScreenState['temperature']

const LABELS: Record<Level, string> = {
  ice: 'Quiet',
  sun: 'Warm',
  hot: 'Hot',
  burning: 'On fire',
}

// Rays per level: more and longer as the room heats up.
const RAYS: Record<Exclude<Level, 'ice'>, { count: number; length: number }> = {
  sun: { count: 8, length: 10 },
  hot: { count: 12, length: 16 },
  burning: { count: 16, length: 22 },
}

/**
 * The session's temperature, for the big screen. Playful on purpose: it is a gauge from
 * flagged messages sent anyway, fading over time, not a measurement (app/domain/temperature.py).
 */
export function TemperatureIcon({ level, size = 160 }: { level: Level; size?: number }) {
  return (
    <figure className={`temperature temperature-${level}`} aria-label={`Temperature: ${LABELS[level]}`}>
      <svg viewBox="0 0 120 120" width={size} height={size} aria-hidden="true">
        {level === 'ice' ? <Ice /> : <Sun level={level} />}
      </svg>
      <figcaption>{LABELS[level]}</figcaption>
    </figure>
  )
}

function Ice() {
  return (
    <g>
      <rect x="28" y="28" width="64" height="64" rx="12" className="ice-body" />
      <path d="M40 44 L52 38 M40 54 L46 51" className="ice-shine" />
    </g>
  )
}

function Sun({ level }: { level: Exclude<Level, 'ice'> }) {
  const { count, length } = RAYS[level]
  const core = 24
  return (
    <g>
      <g className="sun-rays">
        {Array.from({ length: count }, (_, i) => {
          const a = (i / count) * Math.PI * 2
          const r1 = core + 6
          const r2 = r1 + length
          return (
            <line
              key={i}
              x1={60 + Math.cos(a) * r1}
              y1={60 + Math.sin(a) * r1}
              x2={60 + Math.cos(a) * r2}
              y2={60 + Math.sin(a) * r2}
            />
          )
        })}
      </g>
      <circle cx="60" cy="60" r={core} className="sun-core" />
    </g>
  )
}
