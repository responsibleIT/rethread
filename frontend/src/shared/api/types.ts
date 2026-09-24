// Friendly names for the generated schema. Never hand-write a server type: run `npm run gen:api`.
import type { components } from './schema'

type S = components['schemas']

export type FrozenConfig = S['FrozenConfig']
export type TopicIn = S['TopicIn']
export type Topic = S['TopicOut']
export type SessionCreated = S['SessionCreated']
export type StartRequest = S['StartRequest']
export type JoinInfo = S['JoinInfo']
export type Joined = S['Joined']
export type SessionSummary = S['SessionSummary']
export type SessionDetail = S['SessionDetail']
export type RoomTranscript = S['RoomTranscript']

export type TopicView = S['TopicView']
export type MessageView = S['MessageView']
export type NoticeView = S['NoticeView']
export type CardView = S['CardView']
export type PersonalReveal = S['PersonalReveal']
export type PooledReveal = S['PooledRevealView']
export type ConditionTotals = S['ConditionTotalsView']
export type RoomCount = S['RoomCount']
export type DebugCheck = S['DebugCheckView']

export type RoomState = S['RoomState']
export type ConsoleState = S['ConsoleState']
export type ScreenState = S['ScreenState']
export type Phase = RoomState['phase']

/** Everything the server may send on a participant socket. */
export type ParticipantEvent =
  | RoomState
  | S['MessagePosted']
  | S['CardShown']
  | S['ClockTick']
  | S['BudgetUpdated']
  | S['TypingUpdated']
  | S['PresenceUpdated']
  | S['RoundEnded']
  | S['ErrorEvent']

/** Everything the server may send on a facilitator socket. */
export type ConsoleEvent = ConsoleState | S['ClockTick'] | S['AssistOff'] | S['DebugCheckAdded']

/** Everything the server may send on a room screen socket. */
export type ScreenEvent = ScreenState | S['ClockTick'] | S['AssistOff']

export type ClientEvent = S['SendMessage'] | S['CardDecision'] | S['Contest'] | S['Typing']
