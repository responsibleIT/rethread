# Rethread — the classifier

The prompt, the contract it must satisfy, how to call it through the HvA proxy, and a brief
for Claude Code.

This supersedes the earlier version of the prompt in two ways. The model no longer writes the
card text, it selects a line from a fixed set. And straw man has been removed entirely.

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

**Straw man is absent from both lists on purpose.** It is a claim about the gap between what
someone said and what you are answering, and the classifier sees one message with no thread.
It cannot make that judgement even in principle, and it was measured at roughly one correct
flag in seven. Do not add it back because it looks like an omission.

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

The set lives in configuration, is versioned, and is hashed into the session's configuration
snapshot alongside the prompt hash, so a change between the pilot and a session is visible in
the record.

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
8. **Never reintroduce straw man.**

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
