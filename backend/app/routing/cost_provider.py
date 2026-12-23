from dataclasses import dataclass
from typing import Protocol

from app.schemas.models import Mode

EdgeKey = tuple[int, int, int]


class CostProvider(Protocol):
    def __call__(self, edge: EdgeKey, data: dict) -> float | None:
        """Return a non-negative weight, or None to exclude an edge."""
        ...


@dataclass(frozen=True)
class Baseline:
    mode: Mode

    @property
    def attribute(self) -> str:
        return "length_meters" if self.mode == Mode.distance else "baseline_travel_time_seconds"

    def __call__(self, edge: EdgeKey, data: dict) -> float:
        return data[self.attribute]
