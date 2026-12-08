import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable


class RateLimiter:
    """Sliding-window limit on attempts per key.

    shortcut: in memory, so limits are per API process and reset on restart; move to the
    database or Redis when the API runs as more than one instance.
    """

    def __init__(
        self,
        max_attempts: int = 10,
        window_seconds: float = 300,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.clock = clock
        self._attempts: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        """Records an attempt for key. False when the key is over its limit."""
        now = self.clock()
        with self._lock:
            attempts = self._attempts[key]
            while attempts and attempts[0] <= now - self.window_seconds:
                attempts.popleft()
            if len(attempts) >= self.max_attempts:
                return False
            attempts.append(now)
            return True
