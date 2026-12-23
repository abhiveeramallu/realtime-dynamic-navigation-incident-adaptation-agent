from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / "backend/.env", env_prefix="RESQ_", extra="ignore"
    )
    region: str = "Vellore, Tamil Nadu, India"
    bbox: tuple[float, float, float, float] = (79.098, 12.885, 79.176, 12.986)
    graph_dir: Path = ROOT / "data/graph"
    overpass_url: str = "https://overpass-api.de/api/interpreter"
    max_snap_m: float = Field(default=400, gt=0)
    trace_limit: int = Field(default=1500, ge=2, le=10000)

    @model_validator(mode="after")
    def valid_region(self):
        w, s, e, n = self.bbox
        if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
            raise ValueError("Expected bbox [west,south,east,north]")
        return self
