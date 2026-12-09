"""Send the daily emails by hand: `python -m sanket.notifications reminders [--day YYYY-MM-DD]`.

The worker sends them once a day by itself; this runs the same code now, for a check or after
the worker was away. Running it twice sends nothing the second time, because every email is
recorded when it is sent.
"""

import argparse
from collections.abc import Sequence
from datetime import date

from sanket.config import settings
from sanket.mail.sender import mailer_from_settings
from sanket.notifications.reminders import send_deadline_reminders, utc_today
from sanket.observability.logs import configure_logging

REMINDERS = "reminders"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    reminders = commands.add_parser(REMINDERS, help="send the deadline reminders that are due")
    reminders.add_argument(
        "--day", type=date.fromisoformat, default=None, help="act as if today were this day"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    configure_logging()
    args = parse_args(argv)
    day = args.day or utc_today()
    sent = send_deadline_reminders(mailer_from_settings(settings), settings.public_base_url, day)
    print(f"deadline reminders sent: {sent}")


if __name__ == "__main__":
    main()
