"""Pre-fix baseline fixture: check and insert are not atomic."""

from __future__ import annotations

from dataclasses import dataclass, field
from time import sleep


@dataclass
class Activity:
    capacity: int
    registrations: set[str] = field(default_factory=set)

    def register(self, student_id: str) -> bool:
        if student_id in self.registrations or len(self.registrations) >= self.capacity:
            return False
        sleep(0.002)
        self.registrations.add(student_id)
        return True

    def cancel(self, student_id: str) -> bool:
        if student_id not in self.registrations:
            return False
        self.registrations.remove(student_id)
        return True

