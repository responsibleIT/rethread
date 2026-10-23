import type { ScreenState } from '../../shared/api/types'

type Level = ScreenState['rooms'][number]['weather']

const LABELS: Record<Level, string> = {
  calm: 'Calm',
  windy: 'Windy',
  rain: 'Rain and wind',
  storm: 'Stormy',
}

/**
 * A room's temperature as weather, for the big screen. Playful on purpose: it is a gauge
 * from flagged messages sent anyway, fading over time, not a measurement
 * (app/domain/temperature.py).
 */
export function WeatherIcon({ level, size = 160 }: { level: Level; size?: number }) {
  return (
    <figure className={`weather weather-${level}`} aria-label={`Weather: ${LABELS[level]}`}>
      <svg viewBox="0 0 120 120" width={size} height={size} aria-hidden="true">
        {level === 'calm' && <Calm />}
        {level === 'windy' && <Windy />}
        {level === 'rain' && <RainAndWind />}
        {level === 'storm' && <Storm />}
      </svg>
      <figcaption>{LABELS[level]}</figcaption>
    </figure>
  )
}

/**
 * One tile per room, by label only: the live weather during the round, or with `roughest`
 * the roughest it got, for the wrap-up.
 */
export function RoomWeatherGrid({
  rooms,
  roughest = false,
}: {
  rooms: ScreenState['rooms']
  roughest?: boolean
}) {
  const size = roughest ? 56 : rooms.length > 4 ? 96 : 128
  return (
    <ul className={roughest ? 'room-weather compact' : 'room-weather'}>
      {rooms.map((r) => (
        <li key={r.label}>
          <span className="room-weather-label">Room {r.label}</span>
          <WeatherIcon level={roughest ? r.roughest : r.weather} size={size} />
        </li>
      ))}
    </ul>
  )
}

const CLOUD = 'M34 72 a16 16 0 0 1 2-32 a22 22 0 0 1 42-6 a17 17 0 0 1 8 38 z'

// No wind: the flag hangs straight down from its pole.
function Calm() {
  return (
    <g>
      <line x1="44" y1="22" x2="44" y2="104" className="pole" />
      <path d="M46 26 C56 26 60 30 57 44 C55 54 54 60 52 68 L46 68 z" className="flag" />
    </g>
  )
}

function Gusts({ y = 0 }: { y?: number }) {
  return (
    <g className="gusts" transform={`translate(0 ${y})`}>
      <path d="M10 40 h30 a6 6 0 1 0 -6 -6" />
      <path d="M4 58 h40" style={{ animationDelay: '0.4s' }} />
      <path d="M12 76 h26 a6 6 0 1 1 -6 6" style={{ animationDelay: '0.8s' }} />
    </g>
  )
}

// Wind: the flag streams out, gusts blow past.
function Windy() {
  return (
    <g>
      <Gusts />
      <line x1="62" y1="22" x2="62" y2="104" className="pole" />
      <path d="M64 26 C76 20 88 32 108 26 L108 50 C88 56 76 44 64 50 z" className="flag flag-flying" />
    </g>
  )
}

// Rain driven sideways by the wind.
function Drops() {
  return (
    <g className="drops">
      {[42, 56, 70, 84].map((x, i) => (
        <line key={x} x1={x} y1={80} x2={x - 12} y2={98} style={{ animationDelay: `${i * 0.18}s` }} />
      ))}
    </g>
  )
}

function RainAndWind() {
  return (
    <g>
      <path d={CLOUD} className="cloud-grey" />
      <Drops />
      <Gusts y={6} />
    </g>
  )
}

function Storm() {
  return (
    <g>
      <path d={CLOUD} className="cloud-dark" />
      <Drops />
      <path d="M64 64 L52 86 L62 86 L54 108 L76 78 L65 78 L72 64 z" className="bolt" />
      <Gusts y={6} />
    </g>
  )
}
