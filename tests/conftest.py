"""
Configure the tests.

Do not fail Hypothesis tests for slow input generation by default.

Register the hypothesis 'exhaustive' profile to run 10 thousand examples.
Run this profile with ``pytest --hypothesis-profile=exhaustive``
"""

from hypothesis import HealthCheck
from hypothesis import settings

# Slow machines fail the too_slow health check although the code is correct (#333).
# The parent keeps the settings which Hypothesis chooses itself, such as on CI.
settings.register_profile(
    "slow_machines",
    parent=settings.default,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile("slow_machines")
settings.register_profile(
    "exhaustive",
    max_examples=10_000,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile(
    "coverage",
    max_examples=10,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)
settings.register_profile(
    "ci",
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
)
