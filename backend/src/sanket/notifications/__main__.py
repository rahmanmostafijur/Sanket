"""Send the daily emails by hand: `python -m sanket.notifications reminders|digests`.

The worker sends them once a day by itself; this runs the same code now, for a check or after
the worker was away. Running it twice sends nothing the second time, because every email is
recorded when it is sent.
"""

import argparse
from collections.abc import Sequence
from datetime import date

from sanket.config import settings
from sanket.mail.sender import mailer_from_settings
from sanket.notifications.digest import send_saved_search_digests
from sanket.notifications.reminders import send_deadline_reminders, utc_today
from sanket.observability.logs import configure_logging
from sanket.search.client import query_embedding_client
from sanket.search.retrieval import search_config_from_settings

REMINDERS = "reminders"
DIGESTS = "digests"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    reminders = commands.add_parser(REMINDERS, help="send the deadline reminders that are due")
    reminders.add_argument(
        "--day", type=date.fromisoformat, default=None, help="act as if today were this day"
    )
    commands.add_parser(DIGESTS, help="send the saved search digests that are due")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    configure_logging()
    args = parse_args(argv)
    mailer = mailer_from_settings(settings)
    if args.command == DIGESTS:
        sent = send_saved_search_digests(
            mailer,
            settings.public_base_url,
            search_config_from_settings(settings),
            query_embedding_client(settings),
        )
        print(f"saved search digests sent: {sent}")
        return
    day = args.day or utc_today()
    sent = send_deadline_reminders(mailer, settings.public_base_url, day)
    print(f"deadline reminders sent: {sent}")


if __name__ == "__main__":
    main()
