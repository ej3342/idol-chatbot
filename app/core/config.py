from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_DIR = Path(__file__).resolve().parents[2]


def find_env_file() -> Path | None:
    for folder in (PROJECT_DIR, *PROJECT_DIR.parents):
        if (folder / ".env").is_file():
            return folder / ".env"
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="IDOL_", env_file=find_env_file(), env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True
    )

    db_path: Path = PROJECT_DIR / "idol.db"
    data_dir: Path = PROJECT_DIR / "data"
    token_ttl_seconds: int = Field(default=60 * 60, gt=0)
    photos_dir: Path = PROJECT_DIR / "photos"
    upstage_api_key: SecretStr | None = Field(default=None, validation_alias="UPSTAGE_API_KEY", repr=False)
    model_call_limit: int = Field(default=4, gt=0)


settings = Settings()
