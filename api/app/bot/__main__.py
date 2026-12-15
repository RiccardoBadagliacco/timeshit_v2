import argparse
import asyncio
import logging
import sys

from app.bot.runtime import ConfigurationError, Mode, default_mode, run
from app.settings import get_settings

MODES: tuple[Mode, ...] = ("polling", "webhook", "dispatch")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.bot")
    parser.add_argument(
        "mode",
        nargs="?",
        choices=MODES,
        help="polling (default with ENV=dev), webhook (default otherwise), dispatch (outbox only)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = get_settings()
    mode: Mode = args.mode or default_mode(settings)
    try:
        asyncio.run(run(mode, settings))
    except ConfigurationError as exc:
        logging.getLogger(__name__).error("%s", exc)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
