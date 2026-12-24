import os
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Feed:
    url: str
    outlet: str


@dataclass
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    temporal_host: str
    litellm_base_url: str
    embed_base_url: str
    litellm_model: str
    embed_model: str
    embed_dims: int


def load_settings() -> Settings:
    return Settings(
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "thedope"),
        db_user=os.getenv("DB_USER", "postgres"),
        db_password=os.getenv("DB_PASSWORD", "postgres"),
        temporal_host=os.getenv("TEMPORAL_HOST", "localhost:7233"),
        litellm_base_url=os.getenv("LITELLM_BASE_URL", "http://localhost:8080"),
        embed_base_url=os.getenv("EMBED_BASE_URL", "http://localhost:8081"),
        litellm_model=os.getenv("LITELLM_MODEL", "openai/qwen3.6-27b"),
        embed_model=os.getenv("EMBED_MODEL", "qwen3-embedding"),
        embed_dims=int(os.getenv("EMBED_DIMS", "1024")),
    )


def _config_dir() -> Path:
    return Path(os.getenv("CONFIG_DIR", "/app/config"))


def load_feeds() -> list[Feed]:
    path = _config_dir() / "feeds.toml"
    with open(path, "rb") as f:
        data = tomllib.load(f)
    return [
        Feed(url=feed["url"], outlet=feed["outlet"])
        for feed in data.get("feed", [])
    ]
