# Rethread — the classifier

The prompt, the contract it must satisfy, how to call it through the HvA proxy, and a brief
for Claude Code.

This supersedes the earlier version of the prompt in two ways. The model no longer writes the
card text, it selects a line from a fixed set. And straw man was removed entirely; since
prompt v11 it is back, but only from context (section 1).

---

## 1. What the classifier is asked

One message, no thread, two and a half seconds. Three questions:

1. Is there a fallacious argumentative move in this message?
2. If so, is it aimed at **the person** or at **the argument**?
3. Which words triggered it, and which line of card text fits?

It is **not** asked which fallacy it found in order to route. The type is returned for one
purpose only: the disagree panel, shown to the one author who asked for it. Routing is the
binary call, because the binary call is roughly twice as reliable as the family label.

### What each side contains

**Aimed at the person:** ad hominem, tu quoque, guilt by association, poisoning the well,
ridicule, contempt, appeal to tradition.

**Aimed at the argument:** false dilemma, hasty generalisation, slippery slope, false cause,
appeal to fear or consequences.

**Straw man was absent from both lists on purpose, up to prompt v10.** It is a claim about the
gap between what someone said and what you are answering, and the classifier saw one message
with no thread. It could not make that judgement even in principle, and it was measured at
roughly one correct flag in seven.

**Since prompt v11 (2026-10-09) it is on the argument route, from context only.** The
classifier now sees the room's last messages, so the gap can be seen when the other person's
words are in the thread. Three guards keep the old failure out: it has its own line
(`arg_misrepresents`, "Is that what they actually said?"), offered only by v11 on; the parser
rejects any straw man that does not come through that line (`straw_man`); and a straw man on
a message checked with no context fails open (`straw_man_without_context`). Its context is
the last `CONTEXT_MESSAGES` messages only: a misrepresentation of something said earlier is
invisible.

**Appeal to fear routes to the argument side**, although it reads as an emotional move,
because the defect is an unsupported causal chain and the chain is the repairable part.

---

## 2. The output contract

Strict JSON, nothing else. No prose, no markdown fence, no explanation.

```json
{
  "fallacious": true,
  "target": "argument",
  "span": "Or you ban them, or you accept",
  "confidence": 0.86,
  "line_id": "arg_only_options",
  "type": "false dilemma"
}
```

| Field | Type | Rule |
|---|---|---|
| `fallacious` | boolean | Required. |
| `target` | `"person"` or `"argument"` or `null` | Null only when `fallacious` is false. |
| `span` | string or null | Must be an **exact substring** of the message, copied character for character. Never a paraphrase, never normalised, never reordered. |
| `confidence` | number 0 to 1 | The model's own estimate. Not calibrated and not treated as a probability. |
| `line_id` | string or null | One of the ids in section 4. Nothing else is valid. |
| `type` | string or null | Plain name, lower case, from the two lists above. Shown only in the disagree panel. |

When `fallacious` is false, every other field is null.

### Anything else fails open

If the response is not parseable JSON, if `span` is not found verbatim in the message, if
`target` is neither value, or if `line_id` is not in the set, **the message sends unflagged**
and the reason is recorded. A false negative is invisible. A message that will not send in
front of thirty people is not.

---

## 3. The system prompt

The prompt itself lives in `backend/app/classifier/prompts/`, versioned and hashed. The
version there is the one that runs; this section describes it.

**v2 (2026-09-24).** In a live test, v1 missed sarcastic ridicule ("Oh sure, let's just ask
the kids, great plan") and softer appeals to tradition ("We managed fine without phones for
years"). Two causes: v1 named the person-side moves without describing them, and it said
"humour and sarcasm are not fallacies" while listing ridicule, which is usually sarcastic. v2
describes each person-side move by what separates it from plain disagreement, says sarcasm is
ridicule only when it replaces an answer, and adds three person-side examples and one more
negative. On 22 test messages with Sonnet 4.6: person side 9/9 (v1: 7/9), argument side 5/5
(v1: 5/5), cards on the 8 messages that should stay clean 0 (v1: 0). Ridicule and the soft
appeal to tradition scored 0.78, close to the threshold; watch them in the pilot. Sessions run
under v1 keep the v1 hash in their records, which is how the two stay distinguishable.

**v3 (2026-09-24).** Run with the threshold lowered to 0.70, because v3's confidence scale puts
real but arguable moves between 0.65 and 0.85 and too many fell under 0.75. v3 moves appeal to tradition to the argument side (it attacks nobody; the
defect is that longevity does no work as a premise), adds appeal to popularity on the same
side, describes each argument-side move, adds a confidence scale, asks for a confidence even
when nothing is found, and has ten worked examples. This departs from OVERVIEW.md, which lists
appeal to tradition on the person side. Notes that came with v3:

**Four of the ten examples are negatives**, covering blunt disagreement with a correct
rebuttal, frustration plus a flat assertion, sarcasm that still concedes a point, and broken
English carrying a good argument. Those are the shapes the model over-fires on, and the
precision instruction needs something to push against. Keep the balance if you add examples.

**Ten examples is a lot of tokens on every call** inside a 2.5 second budget, and the
measured evidence says few-shot barely helped at the binary level. Time the prompt with and
without them during the proxy probe before assuming the full set is affordable.

**Tradition and popularity both land on `arg_doing_the_work`**, which is vague for two moves
that share an obvious shape. If they fire often in the pilot, a fifth line is warranted,
something like "Does that on its own make it right?" Do not add it before the pilot says so.

**Appeal to popularity has no measurement behind it.** It was not among the eight types in
the thesis. It is here because it is common in these topics and was otherwise invisible, not
because anything says the model can detect it. Appeal to tradition has n = 6 behind it, which
is noise. Watch both in the pilot.

**v4 (2026-09-25).** Thread context. What changed and why:

1. **A CONTEXT block, just before THE SPAN.** The model may now receive the room's preceding
   messages under CONVERSATION SO FAR, then the message under MESSAGE TO JUDGE. The block
   says the earlier messages exist only to show what the final one replies to, and that the
   final message is the only thing judged.
2. **The charitable reading paragraph is the substantive change**, not the mechanics.
   "Context usually makes a message less suspicious, not more … Use the context to find
   charitable readings. It is not there to help you find extra flags." Without it, more input
   reliably produces more flags, which inverts the reason for adding context.
3. **THE SPAN now says "the message being judged"** and forbids a span from the context. A
   span that is found only in a context message fails open as `span_from_context`, counted
   apart from `span_not_in_text`, because its rate is a finding.
4. **Two examples where context turns a flag into a non-flag:** a one-line rebuttal of an
   anecdote, and a sarcastic reply working inside a false dilemma somebody else built.
5. **With no context block, v4 behaves as v3.** Replayed at `CONTEXT_MESSAGES=0` through
   both prompts, all 13 harness cases got the same decision; two confidences moved by 0.01
   to 0.03 because the prompt text itself changed. The prompt hash changes too, and it now
   also covers the context setting, so rows recorded under v3 and v4, or under v4 at N=0 and
   N=5, are distinguishable but not directly comparable unless `CONTEXT_MESSAGES` is compared
   as well.

The setting is `CONTEXT_MESSAGES`, default 5, allowed 0 to 8 (anything else refuses to start).
It sends the room's last N posted messages, oldest first, with pseudonyms; fewer if the room is
younger, never padded. The pinned topic is not sent. Zero sends no context block at all and
the model receives the bare message text, exactly as before. Context text comes from memory,
goes only to the model, and is never stored or logged. Every decision row records the setting
in force, how many messages were actually sent, and the prompt's token count.

**What the harness measured (Sonnet 4.6, temperature 0, 13 cases in
`backend/eval/context_cases.json`):**

- **Budget:** five messages of context add about 60 tokens to a prompt of about 2,700, since
  the system prompt dominates. Median latency stayed near 1.0 s and the slowest check was
  1.2 s at both N=0 and N=5, well inside 2.5 s. The default stays at 5.
- **Spans:** none was taken from a context message, including a case built to tempt it.
- **The v4 examples** come back not flagged with context, as required.
- **The three shapes mostly did not need context with this model.** The correct rebuttal, the
  reply inside someone else's dilemma and the friendly teasing were already judged clean at
  N=0; the precision instructions in v3 do much of what context was meant to do. The case
  where context mattered was a mock insult inside a running joke: flagged at 0.87 alone, 0.67
  with context. At the committed threshold of 0.75 that is a card at N=0 and none at N=5.
- **Controls held:** an author's own false dilemma, an ad hominem, a hasty generalisation and a
  tu quoque that needs context to read were all still flagged at N=5.

Thirteen cases written for the harness is enough to show the budget fits and nothing broke;
it is not enough to say how much context improves precision. The pilot, compared at N=5 and
N=0, is.

Replay the cases with `uv run python -m app.classifier.harness --n 0 5 --csv out.csv`. Add
cases rather than editing them, so runs stay comparable across prompt versions.

**v5 (2026-09-25).** Unsupported claim, a third signal on the argument route:

1. **Added to the argument-side list and described:** a contestable general statement asserted
   with no reason, evidence or example anywhere in the message. The defect is absence, not
   error. It is kept apart from hasty generalisation (a reason that does not carry the weight)
   and excluded for taste, questions and claims supported elsewhere in the message.
2. **A new line id, `arg_unsupported`**, card copy "What is this based on?". It asks rather than
   asserts, needs no name, and repairs cleanly inside the character cap.
3. **Its own threshold**, `THRESHOLD_UNSUPPORTED`, default 0.80, because sweeping claims are
   most of how people argue under a cap and a card on every second message stops meaning
   anything. The threshold actually applied is recorded on each decision row.

Measured on Sonnet 4.6 with twelve messages: all six flat claims were recognised as
unsupported claims; taste, a question and a reasoned claim were left alone. But the confidence
scale from v3 put four of the six at 0.62 to 0.72, so at 0.80 only two produced a card. That is
the brief's intent, since this is the signal that could swamp a session, but the test should
read the per-signal fire rate and tune the threshold from it rather than from this handful.
One tension to watch: WHAT IS NOT A FALLACY still says a confident, unhedged claim is not a
fallacy, which the model may weigh against the new signal.

**v6 (2026-09-25).** Found in testing: "old people are stupid" was flagged as an unsupported
claim alone (0.72) but came back clean with context, because the author's four earlier
messages made the same claim. Asked why, the model said the author was "just venting the same
sentiment repeatedly", with no argument going on, and "bluntness and rudeness are not
fallacies". Two changes:

1. **The CONTEXT block** now says context counts in the author's favour only when it changes
   what the message means (a reply to a question, a quote, an answer to a claim that deserved
   it, a shared joke), not when it repeats it, and that the rule about earlier moves concerns
   moves somebody else made.
2. **The unsupported claim description** now says a flat claim about a group stays one when it
   is rude, blunt, repeated or venting, or when nobody is arguing with it yet.

On the harness at N=5 all 14 cases came out right, including the new `repeated-unsupported`
case and the three context shapes, which stayed clean; the teasing case that v5 still flagged
at 0.67 is now clean too. Judged alone, twelve messages gave the same results as v5: all six
flat claims flagged, taste, a question and blunt disagreement left alone, and one borderline
("a Spanish study found…", read as one case standing in for a rule) flagged as before.

**v7 (2026-09-25).** Found in testing: a reply to a claim that a named politician "was a great
president", saying "don't agree: he is a bastard", was not flagged. The person-side moves were defined around whoever
is being replied to, and unsupported claims only around groups, so an insult aimed at the
subject of someone's claim fell between them. The model called it "bluntness and emotion".

1. **The person-side summary** now says that answering a claim about someone outside the
   discussion (a politician, a public figure, an author) with an insult about that person,
   instead of addressing their record, work or position, is aimed at the person. The ad
   hominem line says the same.
2. **A worked example** with an invented figure ("Mayor Brandt"). A real politician's name in
   the prompt or the fixed cases would bring party politics into the tool, so none is used.

A first attempt added "an insult that answers no claim is opinion, not a move". It did not
catch the reply and it cleared "old people are stupid", so it was dropped. The version that
shipped catches the reply (0.85), but it also flags an insult about a named public figure that
answers no claim (0.82 to 0.87). **That was accepted as a decision**, not missed: the tool now
treats insults about named people as aimed at the person whether or not they answer a claim,
which makes the person route partly a civility check, and banter about public figures will set
it off. The harness case `insult-answers-nothing` records that expectation. On everything
else, the harness and the standalone set gave the same results as v6.

**v8 (2026-09-25).** Found in testing: "if ai is added then errors can increase, if errors
increase then ai is good" failed open as `unparseable` after 4.1 s. On a message that fits no
category neatly (a non sequitur), the model reasoned out loud before the JSON, ran into the
200 token limit and was cut off mid-object. JSON mode is not enforced for Claude through the
proxy, and the proxy refuses an assistant prefill for this model. Two changes: OUTPUT now says
the reply starts with { and holds no reasoning, with uncertainty expressed through the
confidence number; and the parser takes the last complete JSON object if prose still comes
first (a reply cut off before its object closes still fails open). Replayed with its context,
the message now parses every time in about 1 s; the harness stayed at 16 of 16. The verdict
itself is borderline: alone it is flagged as false cause (`arg_doing_the_work`, 0.72), after
a serious point or in a joking thread it comes back clean. Non sequitur is not a move in the
taxonomy; watch how often it comes up.

**v9 (2026-09-26).** Found in testing: "As everyone in this room knows, China, this communist
country, is destroying the world" was flagged only for the appeal to popularity, and Arm B's
writer removed those words and offered the rest, which the author accepted and posted. The
classifier rated the remaining sentence clean: its unsupported claim covered groups,
categories and practices, and did not count a country. v9 adds countries, peoples,
governments and institutions. On seven messages it flagged the four sweeping claims (China,
America, the EU, big tech) and left alone the three that give a reason or mark a view; the
harness stayed at 16 of 16.

**v10 (2026-09-26), running since the same day for live testing.** From v6 on, almost every change patched one
reported case: lists of subjects that kept growing (group, category, practice, country,
people, government, institution), a special clause for politicians, four exceptions for
tone, three separate context rules. The prompt tripled in length while the harness score
stayed flat, and each fix was tested on the case that caused it plus a harness written by the
same hand and extended from the same complaints. v10 rewrites the classifier prompt from
principles: the person route and unsupported claims defined by the shape of the move rather
than lists of subjects; one sentence on tone; one context principle (context clears a
message only when it answers another person's specific point and that changes what it
means; a heated, joking, repetitive or slogan-like exchange never does, nor do the author's
own earlier lines unless one gave the missing reason); examples rebalanced by category, with
subjects unrelated to the harness. It is 11% shorter.

On the sets built from the reported cases it scored a little lower than v9 (harness 14 of 16
against 16; standalone 25 of 27 against 27), closed one of the three known gaps, and put
"old people are stupid" on the person route rather than the argument route. Those sets carry
v9's home advantage, so they cannot decide between the two. The deciding test is the
labelled set below. It was switched on without that test, to judge it in live sessions
instead; every session records the prompt hash, so v9 and v10 sessions can be compared in
History. Going back is one line: `PROMPT_VERSION = "v9"`.

**v11 (2026-10-09), running since the same day.** Two changes, both decided for the
workshop rather than measured into place:

- **Straw man, from context** (section 1). Found in testing: the model was already calling
  "you hate our country and want to cut the military to zero" a straw man when asked, and
  the parser threw it away.
- **Leans towards flagging, on purpose.** "Favour precision" (when a charitable reading
  exists, return clean) and "most messages contain no fallacious move" are gone, replaced by
  "lean towards flagging": a plausible move is flagged and the doubt goes into the
  confidence. The list of what is not a fallacy is shorter (confident and unhedged claims,
  sarcasm with a point, short messages and being wrong are no longer named). Kept from v10:
  grammar and second-language English are never a fallacy, the span rules, and the context
  principle. The earlier messages are now read to understand the judged one, not only to
  clear it.

Harness at N=5, with the three new straw man cases (22 in all, 19 scored): v11 19 of 19, no
card on the 10 should-be-clean cases, both straw men caught and the fair summary left
alone; v10 15 of 19 on the same set (it called the defence straw man an ad hominem and missed
the phones one). With no context (N=0) v11 shows cards on the two teasing cases, which is
the intended lean: the room's thread is what clears them. Expect more cards in sessions than
under v10, mostly on borderline messages the harness does not hold; the lean was asked for,
not measured. Going back is one line: `PROMPT_VERSION = "v10"`.

**v12 (2026-10-09), running since the same day.** The classifier now gets the round's topic
and proposition first, under TOPIC OF THE DISCUSSION, so a short or elliptical message can
be read against what the discussion is about. Found in testing: "coffee today" then
"slavery tomorrow", in a session on a coffee-free workplace, came back clean when "coffee
today" was the room's first message, because nothing said what it referred to. v12 also
says a move may be spread over the author's own consecutive messages and is judged where it
is completed. Earlier prompts never receive the topic block (`sends_topic`), so their runs
stay comparable. It is sent only while `CONTEXT_MESSAGES` is above 0, and costs about 130
prompt tokens per check.

Harness at N=5, two new cases (the split slippery slope with and without an earlier message
on the topic): v12 20 of 21, both split cases caught at 0.72; v11 20 of 21, one caught at
0.55 and the topic-only one missed. v12 put a card on one teasing case (person, 0.62),
in line with v11's lean towards flagging, and closed one more known gap (2 of 3). Going back
is one line: `PROMPT_VERSION = "v11"`.

### Judging on real messages

`python -m app.classifier.labelling export` writes the messages stored in development
sessions (476 from 24 and 25 September) to `backend/eval/private/labelling.csv`, with the
room's earlier messages as context and empty columns for a person to fill in: flag, kind and a
note. The tool's own verdict is left out so it cannot steer the labelling. `score --prompts
v9 v10` then compares versions with those labels: agreement, flags caught, false alarms, and
whether the kind matched, by row number only. The sheet holds participants' messages and is
ignored by git. Labels from someone who did not write the prompts are worth more than the
author's.

### Arm B's writer

Arm B's explanation and rewrite come from a second, separate model call
(`prompts/coach_v1.txt`), made only after the classifier's verdict is final and a card is
going to be shown in an Arm B room. Both arms therefore get identical verdicts; they differ in
the card layer only. The writer receives the message, the kind of problem, the triggering
words, the room context and the character cap, and returns an explanation (at most 300
characters, no fallacy names) and a rewrite (under the cap, not identical to the message, no
invented facts). It gets whatever is left of the same latency budget. On timeout, error or
unusable output there is no card: the message sends and the reason is recorded as
`arm_b_timeout`, `arm_b_error` or `arm_b_unusable`, with the verdict kept on the row so the
rate can be read. The "may be wrong" sentence on the card is fixed text from the application,
not something the model writes. With the fixed-pattern backends a template stands in, so Arm B
can be tried without a proxy key. Nothing the writer produces is stored or logged.

**Writer v2 (2026-09-25): ethics.** Found in testing: the writer turned a claim that men are
stronger than women, offered with "i can prove it" and nothing else, into a polished sentence
beginning "the evidence still shows". It made a demeaning claim more persuasive and supplied
evidence the author never gave. `coach_v2.txt` adds a section on what the writer is for: a
better discussion, never a stronger version of a demeaning or stereotyping message, no
euphemisms that keep the same judgement about a group or person. Where the point of a message
is itself such a judgement, it offers no rewrite (`"rewrite": null`). It may never add facts,
numbers, studies, sources or phrases like "the evidence shows" on any route. Behind the prompt,
the application withholds any suggestion that uses support words the author did not ("evidence",
"studies", "research", "data", "experts", percentages and similar), and any that is empty,
unchanged or over the cap; the card then shows the explanation without a rewrite. Each Arm B
row records `suggestion_status`: offered, declined or withheld. On the test session's messages
it declined to rewrite "men are weak" and "old people are stupid" and still offered rewrites
for an ad hominem, a false dilemma and an unsupported claim about cyclists.

**Writer v3 (2026-09-25): who said what.** Found in testing: after the author's own "cats
are dumb", their "you are a dumbass" was rewritten as "I don't think that's right, can you
explain why you think cats are dumb?", answering the author's own words as if someone else had
said them. The writer now receives the author's name and sees their earlier lines marked
"(the author, earlier)", and `coach_v3.txt` adds WHO SAID WHAT: never treat the author's lines
as someone else's, never invent anyone's position, never answer an imagined point, and offer
no rewrite for a put-down with no point to answer. It also says a rewrite may only remove,
soften, narrow or turn into a question what the author wrote, never add an argument, reason,
example or claim, because the rewrite is sent in the author's name. On seven test messages
the reported case, its mirror (someone else had said it) and a bare insult about a minister's
record are now declined; the false dilemma and the unsupported claim are rewritten by
narrowing only. One rewrite of an ad hominem still added a concession and a line about
teachers. The code check catches added evidence words, not added arguments in plain words, so
reading the offered rewrites stays part of every test.

**Writer v4 (2026-09-26): an inner voice.** Arm B's card became a thought bubble, so the
explanation is now written as the author's own passing thought, in the first person ("Hmm,
I'm setting this up as only two choices…"), never addressing them as "you". The rewrite was
already in the author's voice. The fallibility line on the card became "Just a passing
thought. It could be wrong", and a small "a thought from the tool" tag stays on the bubble so
the authorship is not hidden. **Reverted the same day:** the first-person voice read strangely
in testing, so the writer is back on v3 ("you"), inside the same bubble, with "You could say"
and "Just a thought. It could be wrong."

**Writer v5 and screening (2026-09-26).** The same case showed the writer applying its ethics
to the flagged words only. `coach_v5.txt` tells it to read the rewrite on its own, as a whole,
and return null if what remains is still a hostile, sweeping or unsupported judgement about a
group, country, people, institution or person. Behind the prompt, the application now screens
every suggestion through the classifier, with the same context and thresholds: **the tool
never offers a sentence it would flag itself.** A flagged rewrite, or one whose check cannot
finish in the time left, is withheld and recorded as `self_flagged`; the card shows the
explanation only. This costs one more check, about a second, in Arm B when a rewrite exists.

**Latency, measured 2026-09-25 through the proxy:** Arm A's check took about 1.1 s. Arm B's
took 3.0 to 3.6 s in total: the same 1.1 s check plus about 2 s for the writer (Sonnet 4.6,
median 2.0 s, slowest 2.4 s over six calls). At a 2.5 s budget Arm B would time out on almost
every card and show nothing. Haiku 4.5 as the writer was faster (median 1.6 s) but still over
2.5 s in total, and in that small sample it invented a fact in a rewrite, which the writer is
told never to do. Arm B being slower is by construction; the budget has to be set knowing it.

### Worked examples for the prompt

The prompt includes five examples, deliberately weighted towards negatives, because the
previous version carried only positive examples and the precision instruction had nothing to
push against. One is blunt disagreement and a correct rebuttal, one is frustration plus a flat
assertion, one is broken English carrying a perfectly good argument. None is a fallacy, and
each is a shape the model is otherwise tempted by.

---

## 4. The card line set

The model chooses an id. The application looks up the text. The model never writes it.

| `line_id` | Route | Text shown |
|---|---|---|
| `person_about_person` | person | **Everyone in your group will read this.**<br>This reads as being about the person, not the point. |
| `arg_only_options` | argument | Are those the only options here? |
| `arg_one_case` | argument | Does that follow from one case? |
| `arg_every_step` | argument | Is each step in this chain certain to happen? |
| `arg_doing_the_work` | argument | Is that step doing the work you think it is? |
| `arg_unsupported` | argument | What is this based on? |
| `arg_misrepresents` | argument | Is that what they actually said? (prompt v11 on) |

The set lives in configuration, is versioned, and is hashed into the session's configuration
snapshot alongside the prompt hash, so a change between the pilot and a session is visible in
the record.

**Copy v5 (2026-10-09).** Adds `arg_misrepresents` for straw man. Prompts up to v10 never
list it, so they cannot choose it; sessions from before carry the v4 copy hash.

**Copy v3 (2026-09-24).** `arg_every_step` was "Is every step here as likely as the first?",
which asked the reader to weigh a chain of probabilities mid-sentence, hard in a second
language. It now reads "Is each step in this chain certain to happen?". The model's choice is
unaffected, since it picks the id, not the words. Sessions before this carry the v2 copy hash.

**The person route has one line and always will.** A type-specific line there would be an
accusation with a name attached in all but the name, at precision around 0.4, and the
difference between an ad hominem and guilt by association makes no practical difference to
the author. The argument route has several because a question that misses is merely
irrelevant, which costs nothing.

**A `line_id` whose route contradicts `target` is invalid output.** Fail open.

---

## 5. What the model does not decide

Three things sit in the application, not the prompt:

**The threshold.** The model reports a confidence. The application compares it against the
frozen threshold and discards anything below it. Thresholding is applied in one place,
identically whichever backend produced the number, and the threshold in force is recorded on
every verdict.

**Whether a card is shown at all.** Messages in unmoderated rooms are checked and the verdict
is recorded, but nothing reaches the author.

**Suppressed card text is discarded.** A sub-threshold verdict must not be able to leak its
copy into the response.

---

## 6. Calling it through the HvA proxy

The proxy at `https://llmproxy.hva.nl/v1` is OpenAI-compatible, so LiteLLM reaches it with
the `openai/` prefix and an explicit `api_base`. The call uses `temperature=0` (the same
message must produce the same verdict), `max_tokens=200` (a small JSON object; a low ceiling
caps worst-case latency), the 2.5 s budget as its timeout, `response_format` JSON when the
proxy honours it, and no streaming. The key comes from the environment, never a literal in
the source, never committed.

### What the probe found (2026-09-24)

Run from outside the HvA network, which reaches the proxy. The proxy lists 36 models. **Claude
Opus 4.8, the model first planned, refuses `temperature=0`** (only 1 is accepted), so its
verdicts would not be repeatable, and its slowest call over ten checks was 7.6 s, three times
the budget. Opus 5.5 also refuses temperature 0. Over ten checks each with the real prompt:

| Model | temperature 0 | slowest | median |
|---|---|---|---|
| claude-haiku-4.5 | yes | 1.17 s | 0.87 s |
| claude-sonnet-4.5 | yes | 2.50 s | 1.92 s |
| claude-sonnet-4.6 | yes | 1.08 s | 0.87 s |
| claude-opus-4.8 | no | 7.58 s | 1.34 s |
| claude-opus-5.5 | no | 3.33 s | 1.82 s |

**Opus 4.8 at temperature 1** was also tried, on four borderline messages not in the prompt,
five runs each. It was not repeatable where it matters: one message scored 0.72, 0.75 and
0.78 across identical runs, so its card appeared three times in five. Its slowest calls were
2.6 to 4.1 s, over the budget. Sonnet 4.6 at temperature 0 gave the same card decision on every
run of every message, slowest 2.2 s. The temperature is a setting (`LLM_TEMPERATURE`) and is
recorded in each session's configuration, so a session run warmer can be told apart.

A second round used eight messages (six borderline, two blunt but fine), five runs each,
scored at thresholds 0.70 and 0.75 from the same runs:

- **Opus 4.8 at temperature 1** scattered its confidence between 0.70 and 0.80, right across
  both candidate thresholds. At 0.75 one message got a card in four runs of five; at 0.70 all
  were consistent, but one message scored 0.70 to 0.72, a hair above the line. Lowering the
  threshold moves the boundary; it does not remove the scatter.
- **Sonnet 4.6 at temperature 0** scored 0.78 to 0.85 with almost no scatter: the same
  decision on every run at either threshold, no cards on the fine messages, none over budget.
- **gpt-4.1 at temperature 0** was consistent and confident (0.81 to 0.93), but on the appeal
  to tradition message it returned a person target with an argument line all five times, which
  fails open, so that move would never be flagged. One check took 3.2 s.
- **gpt-4.1-batch** is a batch deployment: the proxy refuses live chat requests to it.

Appeal to tradition sits on the person side in this brief, and gpt-4.1 put it on the argument
side. If the pilot shows the same from Sonnet, making that placement more explicit in the
prompt is the first candidate for a v2.

**The model is `claude-sonnet-4.6`, at temperature 0, with the threshold left at 0.75.** JSON mode is honoured by all five. The accuracy seen in
these runs means little: the test messages were the prompt's own worked examples. Re-run the
probe before each pilot day; proxy behaviour can change without notice.

### Prompt caching (2026-09-25)

The system prompt is identical on every check, so it is marked cacheable (`LLM_PROMPT_CACHE`,
on by default). Through the HvA proxy the first call writes about 3,180 tokens to the cache and
every later call reads them back, reported as `cache_read_input_tokens`; unmarked, the proxy
caches nothing on its own. Anthropic bills cached reads at about a tenth of normal input, and a
cache stays warm for five minutes after each use, which a live round never lets lapse. Latency
did not change (about 1.1 s either way): prompt size is not where the time goes. Verdicts are
unaffected, since the model sees exactly the same text; the harness gave 16 of 16 as before.
Arm B's writer prompt is under the roughly 1,000 token minimum for caching, so it is not marked.

### Probe the proxy before building on it

Unknown until someone runs it from the HvA network: which model ids the proxy exposes,
whether the configured model is reachable, whether `response_format` is honoured, and the
real round-trip latency. That last number is the one the whole pre-send design depends on.
Run the probe twenty times and look at the slowest, not the average. The budget has to hold
for the worst message in a twelve minute round, not the median.

---

## 7. Non-negotiable behaviours

1. **Fail open.** Timeout, error, unparseable output, a span that is not an exact substring
   of the message, a `target` outside the two values, a `line_id` outside the set, or a
   `line_id` whose route contradicts `target`: the message sends unflagged and the reason is
   recorded as an outcome.
2. **No message text can reach persisted storage.** The decision row has no field capable of
   holding message text, a pseudonym or an author identifier.
3. **Thresholding is applied in one place**, however the confidence was produced, and the
   threshold is recorded on every verdict.
4. **Suppressed verdicts discard their card copy.**
5. **The prompt and the line set are versioned and hashed** into the frozen configuration.
6. **The character cap is enforced at the service boundary.**
7. **The model never writes card text.** It selects a `line_id`.
8. **Straw man only from context, only through its own line.** Never without a context block,
   and never from a prompt that does not offer `arg_misrepresents` (section 1).

Three backends, one interface, swapped by one environment variable: `scripted` (planted
phrases, rehearsal and demos), `rule_based` (crude patterns, for building the send path) and
`litellm` (the real thing). That a no-retention demonstration is one environment variable
rather than a separate build is the point of the split.

When the prompt or the line set changes, bump the version and note what the hash change
means for anything already recorded.

---

## 8. Known weaknesses

- **Confidence is self-reported and uncalibrated.** The threshold is a knob, not a
  probability cut. 0.75 is a placeholder.
- **The prompt has never been run against real messages.** Everything is reasoned from
  measurements of a different prompt on a different task.
- **The non-native English case is untested.** It is the main thing the pilot exists to
  probe.
- **One message, no thread.** Relational moves are invisible, by design now rather than by
  accident.
- **Per-type accuracy does not support naming a type anywhere public.** The type is for the
  disagree panel and the debrief, and nowhere else.
- **The author's own earlier messages make the model lenient.** Context is the room's last
  messages whoever wrote them, and when an author builds on their own earlier claims the model
  tends to excuse the next one. "Ai will solve all the problems in the world" is flagged as an
  unsupported claim alone (0.82) and after other people's messages, but comes back clean after
  the author's own "AI is a blessing". Leaving the author's own lines out of the context fixed
  it without breaking any harness case (17 of 18 right against 16 of 18); that was considered
  and declined on 2026-09-25, so the case stays in the harness as a known gap.
- **Non sequitur is not in the taxonomy.** A conclusion that simply does not follow ("if errors
  increase then ai is good") is flagged alone only by stretching false cause, and comes back
  clean in context. Also kept in the harness as a known gap.

- **A thread of slogans lowers the guard.** "DRUGS kill people" is itself borderline (0.55 alone:
  widely held, but sweeping). After a run of one-line claims by several people ("… is the real
  enemy", "… kill people") it came back clean. Most of that context was someone else's, so
  leaving out the author's own lines would not have caught it; the leniency is broader.

The harness reports known gaps on their own line ("known gaps closed 0/2"), so they do not
look like new breaks and a version that closes one shows up at once.
