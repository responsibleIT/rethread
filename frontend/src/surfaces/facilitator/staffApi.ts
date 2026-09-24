import { createContext, useContext } from 'react'
import { request } from '../../shared/api/http'
import type {
  ConsoleState,
  FrozenConfig,
  SessionCreated,
  SessionDetail,
  SessionSummary,
  StartRequest,
  Topic,
  TopicIn,
} from '../../shared/api/types'

/** Every console call, in one place. The token is the Keycloak stand-in for now. */
export function staffApi(token: string) {
  const call = <T,>(path: string, method: 'GET' | 'POST' | 'PUT' | 'DELETE' = 'GET', body?: unknown) =>
    request<T>(`/api/staff${path}`, { method, body, token })

  return {
    token,
    config: () => call<FrozenConfig>('/config'),
    topics: () => call<Topic[]>('/topics'),
    createTopic: (topic: TopicIn) => call<Topic>('/topics', 'POST', topic),
    updateTopic: (id: number, topic: TopicIn) => call<Topic>(`/topics/${id}`, 'PUT', topic),
    deleteTopic: (id: number) => call<void>(`/topics/${id}`, 'DELETE'),
    sessions: () => call<ConsoleState[]>('/sessions'),
    createSession: () => call<SessionCreated>('/sessions', 'POST'),
    start: (id: string, body: StartRequest) => call<ConsoleState>(`/sessions/${id}/start`, 'POST', body),
    setAssist: (id: string, on: boolean) => call<void>(`/sessions/${id}/assist`, 'POST', { on }),
    endRound: (id: string) => call<void>(`/sessions/${id}/end`, 'POST'),
    closeSession: (id: string) => call<void>(`/sessions/${id}`, 'DELETE'),
    history: () => call<SessionSummary[]>('/history'),
    historyDetail: (id: string) => call<SessionDetail>(`/history/${id}`),
  }
}

export type StaffApi = ReturnType<typeof staffApi>

export const StaffContext = createContext<StaffApi | null>(null)

export function useStaff(): StaffApi {
  const api = useContext(StaffContext)
  if (!api) throw new Error('useStaff outside the console')
  return api
}
