import { useEffect, useState } from 'react'
import type { FrozenConfig } from '../../shared/api/types'
import { useStaff } from './staffApi'

const STORAGE_LABEL: Record<string, string> = {
  nothing: 'Nothing a participant writes is kept',
  participants: 'Pseudonyms and room assignments are kept',
  participants_and_messages: 'Pseudonyms and message text are kept',
}

/** Frozen before the day. Shown here, never editable here. */
export function FrozenConfigPanel() {
  const api = useStaff()
  const [config, setConfig] = useState<FrozenConfig | null>(null)
  useEffect(() => {
    api.config().then(setConfig).catch(() => setConfig(null))
  }, [api])
  if (!config) return null

  return (
    <section className="panel frozen">
      <h3>Frozen configuration</h3>
      <dl>
        <dt>Storage</dt>
        <dd className={config.storage_mode === 'nothing' ? '' : 'warn'}>{STORAGE_LABEL[config.storage_mode] ?? config.storage_mode}</dd>
        <dt>Classifier</dt>
        <dd>
          {config.classifier_backend} · {config.model}
          {config.temperature != null && ` · temperature ${config.temperature}`}
        </dd>
        <dt>Thresholds</dt>
        <dd>
          {config.threshold} · unsupported claims {config.threshold_unsupported}
        </dd>
        <dt>Latency budget</dt>
        <dd>{config.latency_budget_s}s</dd>
        <dt>Context</dt>
        <dd>{config.context_messages === 0 ? 'none, each message judged alone' : `last ${config.context_messages} messages in the room`}</dd>
        <dt>Copy set</dt>
        <dd>
          {config.copy_version} · <code>{config.copy_hash}</code>
        </dd>
        {(config.debug_console || config.debug_force_arm) && (
          <>
            <dt>Debug</dt>
            <dd className="warn">
              {[config.debug_console && 'message text in console', config.debug_force_arm && `every room in ${config.debug_force_arm}`]
                .filter(Boolean)
                .join(' · ')}
            </dd>
          </>
        )}
        <dt>Prompt</dt>
        <dd>{config.prompt_hash ? <code>{config.prompt_hash}</code> : 'none (no model prompt)'}</dd>
        <dt>Arm B writer</dt>
        <dd>{config.coach_prompt_hash ? <code>{config.coach_prompt_hash}</code> : 'template (no model)'}</dd>
      </dl>
    </section>
  )
}
