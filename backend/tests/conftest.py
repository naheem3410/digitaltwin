import os

# Keep rate limit counts in memory so tests run without Redis.
os.environ["RATE_LIMIT_STORAGE_URL"] = "memory://"
