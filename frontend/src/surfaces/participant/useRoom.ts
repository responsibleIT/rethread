import { useCallback, useEffect, useReducer, useRef } from 'react'
import type { CardView, MessageView, NoticeView, ParticipantEvent, PersonalReveal, RoomState } from '../../shared/api/types'
import { randomId } from '../../shared/id'
import { useSocket } from '../../shared/socket/useSocket'

/**
 * The phone waits this much longer than the server's check budget. If its timer fires first,
 * the message is treated as posted: the server fails open, so the client must never be
 * stricter than the server. The margin covers the answer's trip back over the network.
 */
const CLIENT_SEND_MARGIN_S = 0.5
const DEFAULT_BUDGET_S = 2.5

/** Refresh "is writing…" this often while keys are pressed; the server forgets it after 5 s. */
const TYPING_REFRESH_MS = 2500

type Pending = { client_id: string; text: string }

export type CardAction = 'send_as_is' | 'accept_suggestion' | 'revise' | 'dont_send'

export type RoomView = {
  snapshot: RoomState | null
  messages: MessageView[]
  pending: Pending | null
  card: CardView | null
  remaining: number
  budget: number
  reveal: PersonalReveal | null
  typing: string[]
  notices: NoticeView[]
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
  typing: [],
  notices: [],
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
        typing: action.typing,
        notices: action.notices,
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
    case 'typing_updated':
      return { ...state, typing: action.typing }
    case 'presence':
      return {
        ...state,
        notices: [...state.notices, action.notice],
        snapshot: state.snapshot && { ...state.snapshot, members: action.members, away: action.away },
      }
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
  const sendTimeoutMs = ((view.snapshot?.latency_budget_s ?? DEFAULT_BUDGET_S) + CLIENT_SEND_MARGIN_S) * 1000
  useEffect(() => {
    if (!pendingId) return
    const timer = setTimeout(() => dispatch({ type: 'local/assume_posted', client_id: pendingId }), sendTimeoutMs)
    return () => clearTimeout(timer)
  }, [pendingId, pendingText, sendTimeoutMs])

  // "is writing…": throttled, and only ever from the composer (never from revising in a card).
  const typingActive = useRef(false)
  const typingSentAt = useRef(0)
  const setTyping = useCallback(
    (active: boolean) => {
      const now = Date.now()
      if (active ? typingActive.current && now - typingSentAt.current < TYPING_REFRESH_MS : !typingActive.current) return
      if (send({ type: 'typing', active })) {
        typingActive.current = active
        typingSentAt.current = now
      }
    },
    [send],
  )

  const sendMessage = useCallback(
    (text: string) => {
      typingActive.current = false // The server clears it on send.
      const pending = { client_id: randomId(), text }
      if (send({ type: 'send_message', ...pending })) dispatch({ type: 'local/send', pending })
      return pending.client_id
    },
    [send],
  )

  const decide = useCallback(
    (action: CardAction, revised?: string) => {
      const card = view.card
      if (!card || !send({ type: 'card_decision', action, text: revised ?? null })) return
      const sent = { send_as_is: card.text, accept_suggestion: card.suggestion ?? card.text, revise: revised ?? card.text }
      const pending = action === 'dont_send' ? null : { client_id: card.client_id, text: sent[action] }
      dispatch({ type: 'local/card_closed', pending })
    },
    [send, view.card],
  )

  const contest = useCallback(() => send({ type: 'contest' }), [send])
  const dismissNotice = useCallback(() => dispatch({ type: 'local/dismiss_notice' }), [])

  return { view, status, sendMessage, decide, contest, dismissNotice, setTyping }
}
