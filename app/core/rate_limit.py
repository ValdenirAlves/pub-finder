from datetime import UTC, datetime, timedelta
from math import ceil
from threading import Lock

MAX_CLIENT_BUCKETS = 4096


class NearbyRateLimiter:
    def __init__(self, per_ip: int, per_day: int, per_month: int) -> None:
        self._limits = (per_ip, per_day, per_month)
        self._lock = Lock()
        self._minute: datetime | None = None
        self._day: datetime | None = None
        self._month: datetime | None = None
        self._clients: dict[str, int] = {}
        self._daily_attempts = 0
        self._monthly_attempts = 0

    def reserve(self, client_ip: str) -> int | None:
        """Reserve an upstream attempt, or return the retry delay in seconds."""
        with self._lock:
            now = datetime.now(UTC)
            minute = now.replace(second=0, microsecond=0)
            day = minute.replace(hour=0, minute=0)
            month = day.replace(day=1)
            if minute != self._minute:
                self._minute = minute
                self._clients.clear()
            if day != self._day:
                self._day = day
                self._daily_attempts = 0
            if month != self._month:
                self._month = month
                self._monthly_attempts = 0

            per_ip, per_day, per_month = self._limits
            attempts = self._clients.get(client_ip, 0)
            blocked_until = []
            if attempts >= per_ip or (not attempts and len(self._clients) >= MAX_CLIENT_BUCKETS):
                blocked_until.append(minute + timedelta(minutes=1))
            if self._daily_attempts >= per_day:
                blocked_until.append(day + timedelta(days=1))
            if self._monthly_attempts >= per_month:
                next_month = (month + timedelta(days=32)).replace(day=1)
                blocked_until.append(next_month)
            if blocked_until:
                return max(1, ceil((max(blocked_until) - now).total_seconds()))

            self._clients[client_ip] = attempts + 1
            self._daily_attempts += 1
            self._monthly_attempts += 1
            return None
