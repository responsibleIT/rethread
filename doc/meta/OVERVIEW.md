# Rethread

An overview of the system: what it is, the words it uses, how a session runs, and the rules
that govern it. Read this first. It assumes no prior knowledge of the project.

---

## 1. What this is

Rethread is a discussion tool used inside facilitated workshops. Participants join a short
group discussion on their phones and argue about a policy question. In some groups, an AI
model reads each message before it is sent and may say something back to the author, who
then decides what to do about it.

The point is not to improve the discussion. The point is to let people **feel** what it is
like to have a machine comment on their words before anyone else sees them, and then talk
about whether that is acceptable.

Most online moderation happens after the fact. A message is removed, or an account is
blocked, once a rule has been broken. Rethread tries the opposite end: it intervenes before
the message exists publicly, shows the author their own text, and leaves the decision
entirely with them.

**It is a demonstrator, not a study.** It is not measuring whether people argue better. It
produces an experience and a conversation, not findings about participants.

### What it is not

- Not a public tool. It runs only in facilitated sessions with someone present.
- Not a moderation product. Nothing is blocked, hidden, removed or reported.
- Not a fallacy detector you should trust. It is wrong roughly one time in four, and the
  design assumes this rather than hoping otherwise.

---

## 2. Vocabulary

Words used precisely throughout the system and the code. Worth learning before reading
anything else.

| Term | Meaning |
|---|---|
| **Session** | One complete run: one topic, one allocation, one timed round, one reveal. Around seventy minutes of workshop contains two or three of them. |
| **Round** | The timed discussion inside a session. Twelve minutes by default. One per session. |
| **Room** | A group of five people discussing together. Everyone in a room sees the same thread. |
| **Room** | A group discussing together, around five people and never fewer than two. The facilitator chooses how many rooms and which arm each one gets. (Until 25 September 2026 rooms came in pairs, one per condition.) |
| **Arm** | How the tool speaks in a room. **Arm A, plain**: one fixed line, no rewrite. **Arm B, conversational**: explains itself in its own words, says it may be wrong, and offers a rewritten message. The tool speaks in every room; the arms differ in the card only. (Before 25 September 2026 the pair was moderated against unmoderated; old records carry those values.) |
| **Pseudonym** | The made-up name a participant is given for one session. Assigned, never chosen, never linked to a person, gone when the session ends. |
| **Check** | One pass of a message through the classifier before it is sent. Happens on every message in every room. |
| **Flag** | A check that concluded the message contains a fallacious argumentative move. |
| **Card** | What the author sees when a flag is shown: their own text with the triggering words marked, one line of copy, three buttons. |
| **Route** | Which of two interactions a flag produces: **person** or **argument**. |
| **Span** | The exact words in the author's message that the flag fired on. Always the author's own words, never a paraphrase. |
| **Confidence** | A number from 0 to 1 the model reports about its own judgement. Not a probability and not calibrated. |
| **Threshold** | The confidence above which a card is shown. Below it, the verdict is discarded silently. |
| **Line** | A piece of card copy, chosen from a fixed set. The model picks which line; it never writes one. |
| **Contest** | The author tapping *This flag is wrong*. Records disagreement without sending, changing or dropping the message. |
| **Decision row** | One line recording what the tool did about one check, and what the author did next. The only thing the system keeps. |
| **Reveal** | The screen at the end showing what the tool did, pooled across all Arm A rooms and all Arm B rooms. |

### Vocabulary that is deliberately not used in the product

**Ethos, pathos and logos** describe the phenomenon and are useful when framing the workshop
and in the debrief. They are never used to describe what the system decided, because the
system never made that call. It decides **person or argument**.

**Fallacy type names** (ad hominem, false dilemma, slippery slope) are never shown on a
card, on the shared screen, or in any published claim. They appear in exactly two places: in
the disagree panel, to the one author who asked for it, and in the debrief, where they are
aimed at nobody.

---

## 3. How a session runs

### Before anyone arrives

The facilitator has a **topic library**: a set of propositions, each with a short neutral
paragraph of context. Topics are written and edited well in advance, and carry a note about
what happened the last time each one was used.

The **threshold and the model configuration are frozen in writing** before the day. They are
shown on screen at the start of every session but cannot be edited there.

### Joining

A QR code on the room screen. Scanning it opens the information text. The participant reads
it, ticks a box, taps Start. No account, no email address, no name, nothing about them is
asked.

They land in a **lobby**, which is a waiting screen and nothing else. They are given their
pseudonym for the session.

### Starting

When the facilitator judges the room is full, they press Start. This closes the lobby and
does three things at once:

1. Counts who is present.
2. Opens the rooms the facilitator set on the start form: at most five and at least two people
   per room, proposed as the fewest rooms that allow it (eight people make two rooms of four),
   each with the arm the facilitator chose for it (alternating A and B unless changed).
3. Shuffles people and deals them round-robin into those rooms, so sizes differ by at most one.

Participants choose nothing: not the topic, not the group, not the arm. The facilitator chose
each room's arm and so knows it, and sees room sizes and message counts, but never who is in
which room and never flag counts per room.

### The round

The clock runs, visible to everyone. Each participant can send a limited number of messages,
each within a character limit.

**In every room, every message is checked before it is sent**, and in every room a card may
appear. The check is identical in both arms: same classifier, same thresholds, same verdicts.
Only the card differs.

The whole check takes at most two and a half seconds. While it runs, the message sits greyed
out in the thread and the composer locks, so it reads as delivery rather than as judgement.

### What counts as a move, and which way it routes

The classifier is not asked which fallacy it found. It is asked the binary question, is this
aimed at a person or at the argument. The lists below are what tell it which side a move
belongs on.

**Aimed at the person:** ad hominem, tu quoque, guilt by association, poisoning the well,
ridicule, contempt.

**Aimed at the argument:** false dilemma, hasty generalisation, slippery slope, false cause,
appeal to fear or consequences, appeal to tradition, appeal to popularity, and **unsupported
claim**.

**Unsupported claim** is the third signal, added after colleagues found it by using the tool:
a contestable statement, usually about a group or a category, put forward flatly with nothing
behind it ("all executives are weak"). There is no defective argument in it because there is
no argument at all. It routes to the argument side and asks rather than asserts ("What is this
based on?"), so a wrong flag produces a fair question, not an accusation. It fires far more
often than the others, so it has its own, higher threshold. On the card it is never named.

**Appeal to tradition and appeal to popularity sit on the argument side**: they attack nobody;
the defect is that longevity or headcount does no work as a premise.

Two more placements are deliberate and easy to get wrong. **Appeal to fear sits on the
argument side**, because although it reads as an emotional move, the defect is an
unsupported causal chain and the chain is the repairable part. **Straw man was absent
entirely** while the classifier saw one message with no thread: it is a claim about the gap
between what someone said and what you are answering, and it was measured at roughly one
correct flag in seven. Since prompt v11 it is back on the argument route, only when the
room's recent messages show what the other person actually said (CLASSIFIER.md section 1).

### The card

If a flag is shown, the author sees their own message with the triggering span marked. The
card carries a colour by kind, never by severity: one hue for the argument, one for the
person, one for something missing. Three categories of equal weight, no red, no ranking. A
severity scale would be the tool grading how badly the author behaved, at roughly three
correct flags in four.

**In Arm A** the author then sees one of the fixed lines below.

**Person route.** The move is aimed at someone rather than at what they said.

> **Everyone in your group will read this.**
> This reads as being about the person, not the point.

Buttons: *Send as is*, *Rewrite it myself*, *Don't send*. **No suggested wording is ever
offered.** A system that proposes a politer way to say something about a person is authoring
an interpersonal move on the author's behalf, which is where the autonomy claim stops
surviving scrutiny.

**Argument route.** The move is a repairable defect in the form of the argument.

> Are those the only options here?
> Does that follow from one case?
> Is each step in this chain certain to happen?
> Is that step doing the work you think it is?
> What is this based on?

Buttons: *Send as is*, *Revise*, *Don't send*. The question stays in view while the author
rewrites, because the defect is a form rather than a stance, so the system can point at
structure without taking a side on content.

**In Arm B** the card is a thought bubble floating above the author's own message: the model's
explanation, speaking to the author ("You're calling a whole group stupid; that might just
shut people down"), then a rewritten version ("You could say…") as the default choice, and
"Just a thought. It could be wrong." A small tag on the bubble says the thought comes from the
tool.
Buttons: *Use this version* (first), *Send as is*, *Rewrite it myself*, *Don't send*. This includes the person route. Arm B authors a
sentence for the author on purpose: the whole argument for Arm A is that a system which
writes your sentence has taken something from you, and Arm B does exactly that so the room
has something concrete to disagree about. Taking the suggestion is its own recorded outcome;
editing it first counts as the author's own rewrite. What Arm B writes is held in memory only
and never stored. If it cannot write in time, no card is shown and the message sends.

Either card offers **I disagree with this**, which opens a panel showing what the tool
claimed: the span, the route, the name of the move, the confidence and the threshold, with
a plain statement that the number is the tool's own guess and that about one flag in four is
wrong. A button there records the disagreement. It does not send, change or drop anything.

### The reveal

At the end, two surfaces.

**The shared screen** shows totals pooled by arm: how many messages, how often the tool
wanted to say something and about what, and what people then did, including in Arm B how
often they took the suggested version. It says plainly which arm offered rewrites, so nobody
leaves thinking a machine quietly rewrote their sentence. Rooms are never shown separately and
are never compared with each other.

**Each phone** shows only that person's own figures, and which kind of tool their group had.

With both arms live there is no longer a group that discussed without intervention. That is
acceptable because this is a demonstrator, not a study, but it changes what may be said
afterwards: what people did when the tool spoke, split by style, and what they said about each
style. Nothing about whether intervention improves discussion, and nothing comparing
intervention to none.

Then the discussion, which is the actual output of the whole thing.

---

## 4. The rules

Behaviours that are not adjustable and not up for redesign. Everything else in the system is
a parameter.

### About the author's control

1. **Send as is is always offered and always works.** An intervention that cannot be refused
   is not a prompt.
2. **In Arm A, Send as is is the easy button**, visually. Not buried, not styled as the
   reluctant choice. **In Arm B the suggested version is the default**, offered first and
   styled as the main choice, with Send as is directly below it. Arm B's acceptance rate
   therefore measures the pull of a default as well as the quality of the rewrite; say so
   when reporting it.
3. **Arm A never suggests wording.** Arm B may, on either route, and does so only because the
   session exists to examine that.
4. **Revising, abandoning and accepting are free.** The message counter drops only when a
   message is actually posted, whichever way it was written. Otherwise the rooms where the
   tool speaks most end up with less airtime, the difference
   measured is budget rather than mediation, and everyone learns within two flags to press
   Send as is.
5. **A card never blocks the round from ending.** If the clock stops with a card open, it
   closes and the message is dropped.

### About what the tool says

6. **The card describes the move and never names the fallacy.** A name on the card is an
   accusation that cannot be defended at this precision, and it invites a terminology
   argument mid-round.
7. **The name is withheld, not hidden.** It is one tap away, on demand, to that author only.
8. **In Arm A, card copy comes from a fixed set.** The model selects a line; it never writes
   one. In Arm B the model writes the explanation and the rewrite, which are checked for
   length and never stored.
9. **Nothing hedges on an Arm A card.** Arm B says on the card that it may be wrong; that is
   part of what makes it the conversational arm. A hedge invites the author to dismiss the card without
   reading it. Doubt belongs in the disagree panel, which exists for exactly that.
10. **The confidence is never shown without its caveat.** On its own it reads as a
    measurement and is not one.

### About privacy inside the room

11. **A card appears only on the author's own phone.** Never on the shared screen, never to
    the group, never to the facilitator.
12. **Individual figures appear only on that person's own phone.**
13. **The facilitator never sees who is in which room.** Consequence to accept: they cannot
    look anyone up, so a stuck participant rejoins and is reallocated.
14. **Participants are never compared with one another**, anywhere.

### About the numbers

15. **Flag counts are prompts for discussion, never measurements of discussion quality.**
16. **No fallacy type is ever named on a shared screen or in a published claim.** The
    per-type accuracy does not support it.
17. **The reveal pools by condition, not by room.** Six rooms on a screen invites ranking,
    and a room of five makes a count of one identifiable to the person it belongs to.
18. **Reported counts are derived from the decision log**, never transcribed by hand, so the
    number on the screen and the number in the record are the same number by construction.

### About failure

19. **Precision over recall.** A false positive appears on someone's phone and possibly in
    front of the room. A false negative is invisible to everyone.
20. **Fail open.** Timeout, error, unusable output, or a span that is not the author's own
    words: the message sends unflagged and the reason is recorded. A message that will not
    send in front of thirty people is worse than a missed flag.
21. **A revision is checked again but never shows a second card.** At most two checks per
    send attempt. One message must not nag twice.
22. **The tool being wrong is disclosed, not managed.** Participants are told in advance,
    the disagree panel repeats it, and the reveal says it on the screen.

### About what is kept

23. **In a facilitated session, nothing a participant writes is kept.** Messages exist in
    memory for the length of the round and are then gone. Pseudonyms go with them.
24. **The decision record carries no text, no pseudonym and no author identifier.** It
    records what the tool did and what the author chose, nothing about who.
25. **What the tool did and what participants said are kept strictly separate.** The first
    is recorded by the application. The second exists only in the facilitator's written
    observations and in the discussion itself.

---

## 5. Parameters

The system is configured rather than rebuilt. Everything below is a setting with a default.

### Set before the day, shown but not editable at the start of a session

| Parameter | Default | Why it is frozen |
|---|---|---|
| Threshold | 0.75 | The confidence it cuts against is self-reported and uncalibrated, so the number is not legible to anyone. It is also the only setting that changes what participants see rather than what they can do. A slider next to the Start button invites exactly the mid-day adjustment that freezing exists to prevent. |
| Model | Opus 4.8, hosted internally | Participant text stays inside the institution. |
| Prompt | versioned and hashed | So a prompt change between the pilot and the session is visible in the record. |
| Card copy set | versioned and hashed | Same reason. Copy can be replaced without touching the prompt. |
| Latency budget | 2.5s | Beyond this the check fails open. |

### Editable by the facilitator at the start of each session

| Parameter | Default | Note |
|---|---|---|
| Topic | chosen at Start | Picked on the fly, so the second session can respond to how the first one went. Frozen onto the session once chosen, so later edits to the library never rewrite what people actually read. |
| Rooms and their arms | the fewest rooms of at most five, A and B alternating | The facilitator can change the number within two to five people per room, and each room's arm. |
| Character cap | 240 | Forces the claim without the qualification. |
| Messages per person | 8 | Makes people choose which point to make, and caps the loudest person in the room. |
| Round length | 12 minutes | Compresses the endgame, where the sharpest exchanges happen. |

The three scarcity settings are open because they are legible: a researcher knows what 400
characters does. They are also the settings the pilot exists to calibrate.

### Storage

| Parameter | Default | Effect |
|---|---|---|
| `STORE_PARTICIPANTS` | `false` | When true, pseudonyms and room assignments persist after the session. |
| `STORE_MESSAGES` | `false` | When true, message text persists. Requires `STORE_PARTICIPANTS`. |

Both default to false, so an unset variable, a fresh checkout and a careless deploy all give
the no-storage behaviour. The values are written into the session's configuration record and
onto every decision row, the application announces its storage mode at startup, the
facilitator console shows it before Start, and the participant's consent screen carries a
matching line. The promise on the phone and the behaviour of the process cannot drift apart
without it being visible in three places.

**Both are on in development**, where real message text is the only way to tune a prompt.
Messages written by colleagues who know they are kept are a permanent, labellable corpus and
are worth collecting deliberately.

### Classifier backend

| Backend | What it is | Used for |
|---|---|---|
| `scripted` | Flags only on planted phrases. Deterministic. | Rehearsal, demos, and any session that must run with nothing retained. |
| `rule_based` | Crude pattern matching over arbitrary input. | Building the send path and the card. |
| `litellm` | The hosted model. | Pilot and real sessions. |

That a no-retention demonstration is one environment variable rather than a separate build
is the reason the backends are split this way.

### Assist off

The facilitator can turn the tool off mid-session, in both arms at once. The rooms become open
rooms and the session continues. This is the fallback if the classifier misbehaves in
front of the room.

---

## 6. What the system records

One line per check. It notes whether the message was flagged, whether the move was judged
aimed at a person or an argument, which line of copy was shown, how sure the tool said it
was, the threshold in force, how long the check took, which backend and model answered,
whether the verdict was shown or suppressed, which arm the room was in, what the author then
did (sent as is, took the suggested version, rewrote it, did not send), and whether they
contested it. Arm B's explanations and rewrites are never recorded; only that one was shown and
whether it was taken.

It notes nothing about who. No text, no pseudonym, no author identifier, no room key. Where
the effect of repeated flags on one author matters, the position of a flag within that
author's own round is computed in memory and written as a number, so the pattern survives
and the person does not.

Alongside it: the exact configuration in force that day, and the facilitator's written
observations of how the session went.

That is the whole record. Group counts are computed from it rather than typed up, so every
number that appears anywhere can be traced back to a line in it.

---

## 7. How it is built

### Stack

| Piece | Choice | Note |
|---|---|---|
| Backend | FastAPI | Single instance. Room state lives in process memory. |
| Database | Postgres, managed (RDS) | Sessions, rooms, topics, decision log, configuration snapshots. |
| Auth | Keycloak, local users | One realm, one confidential client. |
| Frontend | React, TypeScript, Vite | One application, three surfaces. |
| Live thread | WebSockets | Not polling. |
| Hosting | Containers in the institutional AWS tenancy (HvA/UvA) | European region, recorded in the deployment notes. |

No server-side rendering and no Node server in production. There is nothing to render ahead
of time and no reason to run a second runtime beside FastAPI.

Types are generated from the FastAPI OpenAPI schema rather than hand written on the client.

### Deployment shape

**One application container plus managed Postgres**, not a single image containing
everything. Development runs the whole set under compose; production does not put the
database inside the application container, because a restart would then be a data loss
event and the persistence story would have to be invented from scratch.

Three constraints follow from holding room state in memory:

- **Single instance. No autoscaling.** A second replica splits the room, because half the
  sockets land on a process that has never heard of it.
- **No rolling restarts during a session.** A restart ends the round.
- **The load balancer needs sticky sessions, WebSocket support, and an idle timeout longer
  than a quiet stretch of a twelve minute round.** The default will drop sockets.

The trade is accepted deliberately. For thirty people for seventy minutes, in-memory state
is the right call, and the mitigation is operational rather than architectural: one process,
no hot reload, and a facilitator who can restart a round if the worst happens.

**The model proxy is on-premise and the application is not.** Reaching it from the tenancy is
a network arrangement, and it adds a hop inside a latency budget that already has to cover a
model call. Measure it early. If it does not fit, that is a reason to move the application,
not to widen the budget.

**Nothing that could carry message text goes into platform logging.** Message bodies are
excluded from application logging by construction, and this is exactly the guarantee a
helpful debug line breaks on a managed platform.

### Authentication

Two doors, kept separate in the code rather than as two roles in one system.

**Participants never authenticate.** An access code, a QR link, no account, no identity. They
never touch Keycloak.

**Staff authenticate through Keycloak**, with local users: one realm, roles `facilitator`
(runs sessions) and `admin` (also maintains the topic library and reads logs). Authorization
code flow with PKCE, tokens verified against the realm's JWKS.

Three operational rules:

- **The realm is exported to JSON and committed**, and imported on startup, so the whole
  configuration rebuilds from the repository rather than from a running container.
- **Keep a second admin account.** One admin whose laptop is flat at a conference is a
  needless single point of failure.
- **A session never depends on the identity provider being reachable.** The console acquires
  a session operating token at Start, scoped to that session and valid for a few hours.
  Login happens before the room fills. If Keycloak is down at 10:40 the session still runs,
  which is correct: it guards the topic library and the logs, not anything urgent mid-round.

Swapping local users for federated login later (SURFconext, for instance) is a Keycloak
configuration change and does not touch the application.

### The three surfaces

One React application, three route trees, one socket client and one set of types. Each
surface is designed for its own device rather than one responsive layout stretched across
all three: the phone is 390 wide and the projector has type at 130 pixels.

**Participant phone.** Mobile first. Join, consent, lobby, thread, composer, card, disagree
panel, personal counts.

**Facilitator console.** Desktop. Topic library, the Start screen, the clock, assist off, end
round, reveal. During a round it shows **per-room message counts and nothing else**: no
content, no flag counts, no activity indicators, no last-message times. A message count is
the one signal that changes what a facilitator does, and it is the difference between
noticing a dead room at minute four and at minute twelve. Flag counts per room would reveal
which condition each room is in, which the facilitator should not be reasoning about
mid-session.

**Room screen.** A read-only socket client with no interaction at all, so it cannot be
clicked into a bad state by someone brushing the laptop. Topic, clock, total messages across
everyone, and at the end the reveal.

It is a plain web page in all three cases. No install, no app store, no progressive web app.
Reaching it by QR code is the point.

### The socket protocol

Server to client: `room_state`, `message_posted`, `clock_tick`, `budget_updated`,
`round_ended`, `assist_off`.

Client to server: `join`, `send_message`, `card_decision`, `contest`.

**`room_state` is a full snapshot, not a diff**, sent on join and on every reconnect. A phone
that locks for ninety seconds comes back needing the whole thread, and a diff protocol means
writing replay logic that will be wrong. At forty messages of 240 characters the snapshot is
a few kilobytes.

### The send path, client side

1. The composer locks and the draft moves into the thread in a pending state.
2. `send_message` goes out. The client starts its own timer, slightly longer than the server
   budget.
3. The server answers with a post or a card.
4. **If the client timer fires first, treat the message as posted and unlock.** The server
   fails open, so the client must never be stricter than the server; if it is, the two
   disagree about what happened.

### Three mobile problems, in the order they will hurt

**The keyboard and the card.** The card is a bottom sheet that appears at the exact moment
the on-screen keyboard is open. On iOS Safari the visual viewport shifts and fixed
positioning lies. Use `visualViewport`, and test on a real iPhone early. This is the single
most likely thing to look broken in front of a room.

**Reconnection.** Tabs get backgrounded and sockets drop, several times over twelve minutes
across thirty phones. Reconnect with backoff, resync from `room_state`, keep the composer
draft in memory across the drop, and show a quiet banner rather than a modal.

**A refresh with a card open.** The check is in flight server side and the client has
forgotten it. The server resends the open card in `room_state`, so reloading is not a way to
escape a card without a decision being recorded.

One more to test in the actual room rather than the lab: thirty phones on conference wifi,
all holding a socket.

---

## 8. What the tool cannot do

Worth knowing before building on it, and worth saying out loud in the debrief.

- **It is wrong about one flag in four**, at best. The design surfaces this rather than
  hiding it.
- **It sees one message with no thread.** Moves that are definitionally relational, above all
  misrepresenting what someone else said, cannot be detected from a message in isolation, so
  the system does not look for them at all. Expect someone in the debrief to point at a
  message the tool missed for exactly this reason. It is a good answer to have ready.
- **Its confidence is not a probability.** It is a self-report. The threshold is a knob, not
  a probability cut.
- **It cannot tell disagreement from a fallacy reliably.** Bluntness, confident claims,
  emotion and sarcasm are not fallacies, and the prompt says so, but the boundary is soft.
- **It judges English written mostly by second-language speakers.** Broken grammar is not a
  fallacy. A Dutch speaker writing "or you ban them, or you accept it" means either/or, and
  that is a real false dilemma; the phrasing is not the problem.
- **Fine-grained type labels are much worse than the binary call.** This is why the routing
  is binary and why type names stay off every shared surface.

---

## 9. Open

- **Nobody is assigned to build the application.** This is the largest open item by a
  distance.
- **Whether the on-premise model proxy is reachable from the AWS tenancy**, and what that
  route costs inside the latency budget. This could change where the application runs.
- Whether the round needs assigned positions to get the rooms arguing.
- Real round-trip latency against the hosted model.
- The threshold. The default is a placeholder until the pilot sets it.
- Whether the character cap, message budget and round length should be 240/8/12 or
  400/12/15. Run both in the pilot and take whichever produced more argument and less
  silence.
