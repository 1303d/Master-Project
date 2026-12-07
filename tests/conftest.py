"""Every test run is free: ANTHROPIC_API_KEY (the professor's shared class key) is removed for the whole session, so
the API and its tests must pass without it (tests/test_no_paid_key.py)."""
import os

os.environ.pop("ANTHROPIC_API_KEY", None)
