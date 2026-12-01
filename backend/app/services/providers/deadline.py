from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import TypeVar

from app.services.llm import ProviderTimeout

T = TypeVar("T")

# SDK calls are blocking. They run in worker threads so a hard total deadline can be enforced.
_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="llm-call")


def run_with_deadline(call: Callable[[], T], seconds: float) -> T:
    """Run a blocking call and raise ProviderTimeout if it takes longer than `seconds`.

    The SDK timeouts only limit single phases of a request (connect, read), not the total
    time. This limit is a hard cap on the whole call. A call that is still running is not
    killed; it ends on its own when the SDK timeout expires, and its result is ignored.
    """
    future = _executor.submit(call)
    try:
        return future.result(timeout=seconds)
    except FutureTimeoutError as error:
        raise ProviderTimeout(f"No response within {seconds:g} seconds") from error
