import re

from app.classifier.copy_set import LINES, MISREPRESENTS
from app.classifier.prompt import PROMPT_VERSION, SYSTEM_PROMPT, load_prompt, prompt_hash


def test_the_prompt_offers_exactly_the_line_set():
    listed = set(re.findall(r"^  ([a-z_]+)\s{2,}", SYSTEM_PROMPT, flags=re.MULTILINE))
    assert listed == set(LINES)


def test_every_example_uses_a_line_from_the_set():
    used = set(re.findall(r'"line_id": "([a-z_]+)"', SYSTEM_PROMPT))
    assert used and used <= set(LINES)


def test_straw_man_only_from_v11_and_only_with_context():
    # Up to v10 it is mentioned once, to forbid it.
    for version in ("v9", "v10"):
        old = load_prompt(version)
        assert '"straw man"' not in old and MISREPRESENTS not in old
        assert "Never return it." in " ".join(old.split())  # Ignore line wrapping.
    # From v11 it has its own line, and is never offered without a context block.
    new = " ".join(load_prompt("v11").split())
    assert MISREPRESENTS in new and "Without a context block, never return straw man." in new


def test_hash_names_its_version():
    assert prompt_hash(5).startswith(f"{PROMPT_VERSION}-")


def test_every_example_span_is_in_its_message():
    examples = re.findall(r'Message: (.+)\n\{[^}]*?"span": "([^"]+)"', SYSTEM_PROMPT)
    assert examples
    for message, span in examples:
        assert span in message
