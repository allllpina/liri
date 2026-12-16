"""Rate limiting (slowapi). Counters live in memory, so they are per process.

When Redis arrives (roadmap phase 1) pass `storage_uri="redis://..."` to share
the counters between workers and keep them across restarts.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

LOGIN_LIMIT = "10/minute"
REGISTER_LIMIT = "5/minute"
REFRESH_LIMIT = "30/minute"

limiter = Limiter(key_func=get_remote_address, strategy="moving-window")
