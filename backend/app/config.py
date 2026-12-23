from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
REGION = "Los Angeles, California"

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / "backend/.env",env_prefix="RESQ_",extra="ignore")
    graph_dir:Path=ROOT/'data/graph'
    max_snap_m:float=Field(default=400,gt=0)
    trace_limit:int=Field(default=1500,ge=2,le=10000)
