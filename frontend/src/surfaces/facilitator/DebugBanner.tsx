import { useEffect, useState } from 'react'
import type { FrozenConfig } from '../../shared/api/types'
import { useStaff } from './staffApi'

/** Impossible to miss: the testing switches break rules that real sessions depend on. */
export function DebugBanner() {
  const api = useStaff()
  const [config, setConfig] = useState<FrozenConfig | null>(null)
  useEffect(() => {
    api.config().then(setConfig).catch(() => setConfig(null))
  }, [api])
  if (!config || !(config.debug_console || config.debug_force_arm)) return null

  const on = [
    config.debug_console && 'DEBUG_CONSOLE: message text is shown here',
    config.debug_force_arm && `DEBUG_FORCE_ARM: every room is in ${config.debug_force_arm}`,
  ].filter(Boolean)
  return (
    <div className="debug-banner" role="alert">
      <strong>Debug mode, not for real sessions.</strong> {on.join(' · ')}
    </div>
  )
}
