"""The system prompt for the model backend, and the user message sent with it.

The prompt is loaded from a versioned file. To change it, add a new file and point
PROMPT_VERSION at it, rather than editing an old one: old versions are the record of what ran.

v2: describes each person-side move and separates ridicule from harmless sarcasm.
v3: appeal to tradition moves to the argument side; appeal to popularity is added.
v4: context handling. The model may see the room's preceding messages, and is told to use
    them only to find charitable readings. With no context it behaves as v3.
v5: unsupported claim, a third signal on the argument route (arg_unsupported).
v6: context excuses a message only when it changes its meaning, not when it repeats it; a
    flat claim about a group stays one when rude, repeated or unanswered.
v7: answering a claim about someone outside the discussion (their record, work or position)
    by insulting that person is aimed at the person; one worked example, invented name.
v8: the reply must start with { and hold no reasoning; uncertainty goes in the confidence.
v9: unsupported claims include sweeping claims about a country, a people, a government or an
    institution.
v10: the same rules rewritten from principles instead of patches: moves defined by shape, one
    tone rule, one context principle, examples rebalanced by category. Switched on 2026-09-26
    for live testing.
v11: straw man, only from context and through its own line (arg_misrepresents); leans
    towards flagging on purpose, for the workshop; the earlier messages are read to understand
    the one judged. Switched on 2026-10-09.
v12: the round's topic and proposition come first, so a message can be read against what the
    discussion is about ("coffee today" in a discussion about banning coffee at work).
    Switched on 2026-10-09.
See doc/meta/CLASSIFIER.md section 3 for the reasons behind each version.
"""

import hashlib
from pathlib import Path

from app.classifier.base import Thread

PROMPT_VERSION = "v12"

PROMPTS = Path(__file__).parent / "prompts"


def load_prompt(version: str) -> str:
    """A prompt version by name (v1 to v12), for comparisons; the app runs PROMPT_VERSION."""
    return (PROMPTS / f"{version}.txt").read_text(encoding="utf-8")


SYSTEM_PROMPT = load_prompt(PROMPT_VERSION)

TOPIC_HEADER = "TOPIC OF THE DISCUSSION (context only, do not judge it)"
CONTEXT_HEADER = "CONVERSATION SO FAR (context only, do not judge these)"
JUDGE_HEADER = "MESSAGE TO JUDGE"


def prompt_hash(context_messages: int, version: str = PROMPT_VERSION) -> str:
    """Covers the prompt text and the context setting, so a run with five messages of
    context and a run with none are distinguishable from the configuration record alone."""
    text = SYSTEM_PROMPT if version == PROMPT_VERSION else load_prompt(version)
    material = f"{text}\ncontext_messages={context_messages}"
    return f"{version}-{hashlib.sha256(material.encode()).hexdigest()[:12]}"


def sends_topic(version: str) -> bool:
    """Prompts from v12 on are told about the topic block; earlier ones never get it."""
    return int(version.removeprefix("v")) >= 12


def user_message(text: str, thread: Thread | None, with_topic: bool = False) -> str:
    """The message as the model receives it.

    With no preceding messages (and no topic) this is the bare text, exactly as before context
    existed. With some, the room's recent lines come first, oldest first, then the message to
    judge, each with its author's pseudonym, because who said what to whom is what tu quoque
    turns on. With `with_topic`, the round's topic comes before everything else.
    """
    topic = thread.topic if thread and with_topic else None
    if thread is None or not (thread.before or topic):
        return text
    lines = [TOPIC_HEADER, topic, ""] if topic else []
    if thread.before:
        lines += [CONTEXT_HEADER]
        lines += [f"{line.pseudonym}: {line.text}" for line in thread.before]
        lines += [""]
    lines += [JUDGE_HEADER, f"{thread.author}: {text}"]
    return "\n".join(lines)
