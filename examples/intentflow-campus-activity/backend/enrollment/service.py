"""Thread-safe, in-memory activity enrollment for the IntentFlow demo."""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock


@dataclass
class Activity:
    capacity: int
    registrations: set[str] = field(default_factory=set)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def register(self, student_id: str) -> bool:
        """Atomically register once without exceeding capacity."""
        with self._lock:
            if student_id in self.registrations:
                return False
            if len(self.registrations) >= self.capacity:
                return False
            self.registrations.add(student_id)
            return True

    def cancel(self, student_id: str) -> bool:
        """Preserve existing cancellation behavior."""
        with self._lock:
            if student_id not in self.registrations:
                return False
            self.registrations.remove(student_id)
            return True

