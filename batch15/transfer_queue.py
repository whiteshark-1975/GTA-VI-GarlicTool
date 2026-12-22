"""One optional, process-local action waiting on service health."""
from dataclasses import dataclass
from time import monotonic
from typing import Callable


STATES = frozenset({"online", "offline", "busy", "unknown"})


@dataclass(frozen=True, eq=False)
class Request:
    label: str
    mode: str
    run: Callable[[Callable[[str], None], object], object]
    inputs: Callable[[], object] | None = None


class TransferQueue:
    def __init__(self, *, now=monotonic, max_health_age=20):
        self._now = now
        self._max_health_age = max_health_age
        self.state = "unknown"
        self.detail = "Checking service status…"
        self._checked = None
        self.pending = None
        self._prepared = False
        self._snapshot = None

    @property
    def ready(self):
        return (self.state == "online" and self._checked is not None
                and self._now() - self._checked <= self._max_health_age)

    def report(self, state, detail):
        self.state = state if isinstance(state, str) and state in STATES else "unknown"
        self.detail = detail if isinstance(detail, str) else ""
        self._checked = self._now()

    def enqueue(self, request):
        if self.pending is not None:
            return False
        self.pending = request
        self._prepared = request.inputs is None
        self._snapshot = None
        return True

    def prepare(self, request, snapshot):
        if request is not self.pending or self._prepared:
            return False
        self._snapshot = snapshot
        self._prepared = True
        return True

    def cancel(self, request=None):
        current = self.pending
        if current is None or request is not None and request is not current:
            return None
        self.pending = None
        self._prepared = False
        self._snapshot = None
        return current

    def take(self, *, idle):
        if not (idle and self.ready and self._prepared):
            return None
        snapshot = self._snapshot
        return self.cancel(), snapshot
