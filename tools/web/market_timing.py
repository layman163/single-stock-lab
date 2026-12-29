"""One elapsed-time boundary for SIP eligibility, scheduling and provider queries."""

from datetime import timedelta, timezone

BUFFER_SECONDS = 5
SIP_DELAY_MINUTES = 15
SIP_LAG = timedelta(minutes=SIP_DELAY_MINUTES, seconds=BUFFER_SECONDS)


def sip_cutoff(now):
    """Latest eligible SIP close. Input and result are timezone-aware."""
    return (now.astimezone(timezone.utc) - SIP_LAG).astimezone(now.tzinfo)
