import { useCallback, useEffect, useReducer } from 'react'
import type { CardView, MessageView, ParticipantEvent, PersonalReveal, RoomState } from '../../shared/api/types'
import { randomId } from '../../shared/id'
import { useSocket } from '../../shared/socket/useSocket'

/**
 * Slightly longer than the server's 2.5 s budget. If it fires first, the message is treated
 * as posted: the server fails open, so the client must never be stricter than the server.
 */
const CLIENT_SEND_TIMEOUT_MS = 3000

type Pending = { client_id: string; text: string }

export type RoomView = {
  snapshot: RoomState | null
  messages: MessageView[]
  pending: Pending | null
  card: CardView | null
  remaining: number
  budget: number
  reveal: PersonalReveal | null
  notice: string | null
}

type Action =
  | ParticipantEvent
  | { type: 'local/send'; pending: Pending }
  | { type: 'local/assume_posted'; client_id: string }
  | { type: 'local/card_closed'; pending: Pending | null }
  | { type: 'local/dismiss_notice' }

const initial: RoomView = {
  snapshot: null,
  messages: [],
  pending: null,
  card: null,
  remaining: 0,
  budget: 0,
  reveal: null,
  notice: null,
}

function reducer(state: RoomView, action: Action): RoomView {
  switch (action.type) {
    case 'room_state': {
      // A full snapshot: replace, don't merge. Keep only a pending send the server hasn't posted.
      const posted = new Set(action.messages.map((m) => m.client_id))
      const pending = action.card
        ? { client_id: action.card.client_id, text: action.card.text }
        : state.pending && !posted.has(state.pending.client_id)
          ? state.pending
          : null
      return {
        ...state,
        snapshot: action,
        messages: action.messages,
        card: action.card ?? null,
        pending,
        remaining: action.remaining_seconds,
        budget: action.budget_left,
        reveal: action.reveal ?? null,
      }
    }
    case 'message_posted': {
      const message = action.message
      const exists = state.messages.some((m) => m.client_id === message.client_id)
      return {
        ...state,
        messages: exists
          ? state.messages.map((m) => (m.client_id === message.client_id ? message : m))
          : [...state.messages, message],
        pending: state.pending?.client_id === message.client_id ? null : state.pending,
      }
    }
    case 'card':
      return { ...state, card: action.card, pending: { client_id: action.card.client_id, text: action.card.text } }
    case 'clock_tick':
      return { ...state, remaining: action.remaining_seconds }
    case 'budget_updated':
      return { ...state, budget: action.budget_left }
    case 'round_ended':
      return {
        ...state,
        reveal: action.reveal,
        card: null,
        pending: null,
        snapshot: state.snapshot && { ...state.snapshot, phase: 'ended' },
      }
    case 'error':
      return { ...state, notice: action.detail, pending: state.card ? state.pending : null }
    case 'local/send':
      return { ...state, pending: action.pending, notice: null }
    case 'local/assume_posted': {
      const pending = state.pending
      if (!pending || pending.client_id !== action.client_id || state.card) return state
      const assumed: MessageView = {
        id: `local-${pending.client_id}`,
        client_id: pending.client_id,
        pseudonym: state.snapshot?.pseudonym ?? '',
        text: pending.text,
        posted_at: new Date().toISOString(),
      }
      return { ...state, pending: null, messages: [...state.messages, assumed] }
    }
    case 'local/card_closed':
      return { ...state, card: null, pending: action.pending }
    case 'local/dismiss_notice':
      return { ...state, notice: null }
  }
}

export function useRoom(token: string) {
  const [view, dispatch] = useReducer(reducer, initial)
  const { status, send } = useSocket<ParticipantEvent>({ path: '/ws/participant', token, onEvent: dispatch })

  // The client-side send timer. Restarts for every new pending text, including a revision.
  const pendingId = view.card ? null : view.pending?.client_id
  const pendingText = view.pending?.text
  useEffect(() => {
    if (!pendingId) return
    const timer = setTimeout(() => dispatch({ type: 'local/assume_posted', client_id: pendingId }), CLIENT_SEND_TIMEOUT_MS)
    return () => clearTimeout(timer)
  }, [pendingId, pendingText])

  const sendMessage = useCallback(
    (text: string) => {
      const pending = { client_id: randomId(), text }
      if (send({ type: 'send_message', ...pending })) dispatch({ type: 'local/send', pending })
      return pending.client_id
    },
    [send],
  )

  const decide = useCallback(
    (action: 'send_as_is' | 'revise' | 'dont_send', revised?: string) => {
      const card = view.card
      if (!card || !send({ type: 'card_decision', action, text: revised ?? null })) return
      const pending =
        action === 'dont_send' ? null : { client_id: card.client_id, text: action === 'revise' ? revised! : card.text }
      dispatch({ type: 'local/card_closed', pending })
    },
    [send, view.card],
  )

  const contest = useCallback(() => send({ type: 'contest' }), [send])
  const dismissNotice = useCallback(() => dispatch({ type: 'local/dismiss_notice' }), [])

  return { view, status, sendMessage, decide, contest, dismissNotice }
}
