"""What each bucket allows, taken from the settings."""

from dataclasses import dataclass
from typing import Literal

from sanket.config import Settings

Bucket = Literal["default", "search"]


@dataclass(frozen=True)
class RateLimits:
    window_seconds: int = 60
    default_requests: int = 120
    search_requests: int = 30
    trusted_proxy_hops: int = 0
    # Sign-up and log-in, per client address and per email.
    auth_requests: int = 10
    auth_email_requests: int = 5
    # CV imports, per owner.
    cv_requests: int = 5
    # Questions to Ask Sanket, per person and per client address of a visitor with no account.
    ask_requests: int = 10
    ask_guest_requests: int = 3
    # Asking for the matching of a profile to be queued again, per owner.
    retry_matching_requests: int = 5
    # Password-reset requests and contact messages, per hour.
    forgot_ip_per_hour: int = 10
    forgot_email_per_hour: int = 3
    contact_per_hour: int = 5

    def for_bucket(self, bucket: Bucket) -> int:
        return self.search_requests if bucket == "search" else self.default_requests


def limits_from_settings(config: Settings) -> RateLimits:
    return RateLimits(
        window_seconds=config.rate_limit_window_seconds,
        default_requests=config.rate_limit_default_requests,
        search_requests=config.rate_limit_search_requests,
        trusted_proxy_hops=config.trusted_proxy_hops,
        auth_requests=config.rate_limit_auth_requests,
        auth_email_requests=config.rate_limit_auth_email_requests,
        cv_requests=config.rate_limit_cv_requests,
        ask_requests=config.rate_limit_ask_requests,
        ask_guest_requests=config.rate_limit_ask_guest_requests,
        retry_matching_requests=config.rate_limit_retry_matching_requests,
        forgot_ip_per_hour=config.rate_limit_forgot_ip_per_hour,
        forgot_email_per_hour=config.rate_limit_forgot_email_per_hour,
        contact_per_hour=config.rate_limit_contact_per_hour,
    )
