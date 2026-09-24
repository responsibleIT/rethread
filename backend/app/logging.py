"""Logging setup. Message bodies are never logged, by construction: no module in this codebase
passes message text to a logger, and uvicorn's access log never sees socket frames."""

import logging


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
