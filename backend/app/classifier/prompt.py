"""The system prompt for the model backend, loaded from a versioned file.

To change the prompt, add a new file (v2.txt) and point PROMPT_VERSION at it, rather than
editing v1.txt in place. The hash is recorded on every decision row, so a session run under v1
stays distinguishable from one run under v2.
"""

import hashlib
from pathlib import Path

# v2: describes each person-side move and separates ridicule from harmless sarcasm, after v1
# missed sarcastic ridicule and softer appeals to tradition (doc/meta/CLASSIFIER.md section 3).
PROMPT_VERSION = "v2"

SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.txt").read_text(
    encoding="utf-8"
)

PROMPT_HASH = f"{PROMPT_VERSION}-{hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()[:12]}"
