import pytest

# Marks a test that describes behaviour that is not implemented yet (TDD).
# strict=True: when the behaviour gets implemented the test passes, pytest reports
# it as a failure, and the marker must be removed. The test itself is not changed.
pending = pytest.mark.xfail(strict=True, reason="Not implemented yet")
