from __future__ import annotations

import logging
import sys

from solitaire.constants import LOG_PATH
from solitaire.ui import SolitaireApp


def main() -> int:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [logging.FileHandler(LOG_PATH, encoding="utf-8")]
    if not getattr(sys, "frozen", False):
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s", handlers=handlers)
    try:
        app = SolitaireApp()
        app.run()
        return 0
    except Exception:
        logging.exception("The game closed because of an unexpected error.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
