"""Daily limits on questions and money.

The check and the increment are one SQL statement, so two requests at the same
moment cannot both take the last question. A question reserves its estimated
cost before the model is called and is corrected to the real cost afterwards.
If the visitor cancels, the estimate stays: some of it was really spent.
"""

import time
from collections import defaultdict, deque
from dataclasses import dataclass

import asyncpg

from clausebook.config import Settings
from clausebook.services.errors import ServiceError

_EVERYONE = "everyone"
_TODAY = "(now() AT TIME ZONE 'utc')::date"
_NO_LIMIT = 2**31 - 1

_TAKE = f"""
    INSERT INTO daily_usage (day, subject, uses, cost_micros)
    SELECT {_TODAY}, $1::text, 1, $2::bigint WHERE 1 <= $3 AND $2 <= $4
    ON CONFLICT (day, subject) DO UPDATE
        SET uses = daily_usage.uses + 1,
            cost_micros = daily_usage.cost_micros + excluded.cost_micros
        WHERE daily_usage.uses < $3
            AND daily_usage.cost_micros + excluded.cost_micros <= $4
    RETURNING uses
"""


@dataclass(frozen=True, slots=True)
class Caller:
    """Who is asking. Both values are hashes; no address is stored."""

    owner: str
    address: str


@dataclass(frozen=True, slots=True)
class Reservation:
    caller: Caller
    cost_micros: int


class DailyLimits:
    def __init__(self, pool: asyncpg.Pool, settings: Settings) -> None:
        self._pool = pool
        self._settings = settings

    async def reserve_question(self, caller: Caller, estimated_cost_usd: float) -> Reservation:
        """Count one question, or raise if the visitor, the address or the budget is used up."""
        cost = round(estimated_cost_usd * 1_000_000)
        budget = round(self._settings.daily_budget_usd * 1_000_000)
        async with self._pool.acquire() as connection, connection.transaction():
            for subject, limit in (
                (f"visitor:{caller.owner}", self._settings.questions_per_visitor_per_day),
                (f"address:{caller.address}", self._settings.questions_per_address_per_day),
            ):
                if await connection.fetchval(_TAKE, subject, 0, limit, _NO_LIMIT) is None:
                    raise ServiceError(
                        "daily_limit_reached",
                        "You have used today's questions. The prepared answers and the passage"
                        " search still work, and the limit resets at midnight UTC.",
                        429,
                    )
            if await connection.fetchval(_TAKE, _EVERYONE, cost, _NO_LIMIT, budget) is None:
                raise ServiceError(
                    "budget_spent",
                    "The demo has spent its model budget for today. The prepared answers and the"
                    " passage search still work.",
                    429,
                )
        return Reservation(caller, cost)

    async def settle(self, reservation: Reservation, actual_cost_usd: float) -> None:
        difference = round(actual_cost_usd * 1_000_000) - reservation.cost_micros
        await self._pool.execute(
            f"UPDATE daily_usage SET cost_micros = greatest(0, cost_micros + $1)"
            f" WHERE day = {_TODAY} AND subject = $2",
            difference,
            _EVERYONE,
        )

    async def give_back(self, reservation: Reservation) -> None:
        """The model failed, so the visitor gets the question back."""
        await self._pool.execute(
            f"UPDATE daily_usage SET uses = uses - 1"
            f" WHERE day = {_TODAY} AND subject = ANY($1) AND uses > 0",
            [f"visitor:{reservation.caller.owner}", f"address:{reservation.caller.address}"],
        )

    async def count_upload(self, caller: Caller) -> None:
        subject = f"uploads:{caller.address}"
        if await self._pool.fetchval(_TAKE, subject, 0, 10, _NO_LIMIT) is None:
            raise ServiceError(
                "upload_limit_reached", "Too many uploads today. Try again tomorrow.", 429
            )

    async def questions_left(self, caller: Caller) -> int:
        used: int | None = await self._pool.fetchval(
            f"SELECT uses FROM daily_usage WHERE day = {_TODAY} AND subject = $1",
            f"visitor:{caller.owner}",
        )
        return max(0, self._settings.questions_per_visitor_per_day - (used or 0))


class SearchThrottle:
    """At most `limit` searches a minute per address, counted in this process.

    Searching costs CPU, not money, so an exact count shared between several
    servers is not worth a database write for each request.
    """

    def __init__(self, limit: int = 40, window_seconds: float = 60) -> None:
        self._limit = limit
        self._window = window_seconds
        self._seen: defaultdict[str, deque[float]] = defaultdict(deque)

    def check(self, address: str) -> None:
        now = time.monotonic()
        if len(self._seen) > 10_000:
            self._seen.clear()
        times = self._seen[address]
        while times and times[0] < now - self._window:
            times.popleft()
        if len(times) >= self._limit:
            raise ServiceError("busy", "Too many searches in a row. Wait a minute.", 429)
        times.append(now)
