import time
from typing import Dict


START_TIME = time.time()
_counters: Dict[str, float] = {
    "requests_total": 0.0,
    "errors_total": 0.0,
    "request_duration_ms_sum": 0.0,
}


def observe_request(duration_ms: float) -> None:
    _counters["requests_total"] += 1.0
    _counters["request_duration_ms_sum"] += float(duration_ms)


def observe_error() -> None:
    _counters["errors_total"] += 1.0


def snapshot() -> Dict[str, float]:
    return dict(_counters)


