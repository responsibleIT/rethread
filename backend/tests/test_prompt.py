import re

from app.classifier.copy_set import LINES
from app.classifier.prompt import PROMPT_VERSION, SYSTEM_PROMPT, prompt_hash


def test_the_prompt_offers_exactly_the_line_set():
    listed = set(re.findall(r"^  ([a-z_]+)\s{2,}", SYSTEM_PROMPT, flags=re.MULTILINE))
    assert listed == set(LINES)


def test_every_example_uses_a_line_from_the_set():
    used = set(re.findall(r'"line_id": "([a-z_]+)"', SYSTEM_PROMPT))
    assert used and used <= set(LINES)


def test_straw_man_is_never_offered():
    # Mentioned once, to forbid it; never as a type the model may return.
    assert '"straw man"' not in SYSTEM_PROMPT
    assert "Never return it." in " ".join(SYSTEM_PROMPT.split())  # Ignore line wrapping.


def test_hash_names_its_version():
    assert prompt_hash(5).startswith(f"{PROMPT_VERSION}-")


def test_every_example_span_is_in_its_message():
    examples = re.findall(r'Message: (.+)\n\{[^}]*?"span": "([^"]+)"', SYSTEM_PROMPT)
    assert examples
    for message, span in examples:
        assert span in message
