import { HvaLogo } from './HvaLogo'
import './brand.css'

/** The two partners behind Rethread: HvA and the AI, Media & Democracy Lab. */
export function Brand({ size = 'small' }: { size?: 'small' | 'large' }) {
  const height = size === 'large' ? 30 : 18
  return (
    <span className={`brand brand-${size}`}>
      <a href="https://www.amsterdamuas.com/" target="_blank" rel="noreferrer" className="brand-hva">
        <HvaLogo height={height} />
      </a>
      <a href="https://www.aim4dem.nl/" target="_blank" rel="noreferrer" className="brand-plate">
        <img src="/about/aimd-logo.png" alt="AI, Media & Democracy Lab" height={height + 8} />
      </a>
    </span>
  )
}
