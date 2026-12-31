from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_DIR = Path(__file__).resolve().parents[2]


def find_env_file() -> Path | None:
    for folder in (PROJECT_DIR, *PROJECT_DIR.parents):
        if (folder / ".env").is_file():
            return folder / ".env"
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="IDOL_",
        env_file=find_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )

    db_path: Path = PROJECT_DIR / "idol.db"
    data_dir: Path = PROJECT_DIR / "data"
    token_ttl_seconds: int = Field(default=60 * 60, gt=0)
    photos_dir: Path = PROJECT_DIR / "photos"
    upstage_api_key: SecretStr | None = Field(default=None, validation_alias="UPSTAGE_API_KEY", repr=False)
    service_api_key: SecretStr = Field(validation_alias="SERVICE_API_KEY", repr=False)
    manager_password: SecretStr = Field(validation_alias="MANAGER_PASSWORD", repr=False)
    git_sha: str = Field(default="unknown", validation_alias="GIT_SHA")
    deployed_at: str = Field(default="unknown", validation_alias="DEPLOYED_AT")
    model_call_limit: int = Field(default=4, gt=0)

    @field_validator("service_api_key", "manager_password")
    @classmethod
    def require_nonblank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("빈 인증 값은 사용할 수 없습니다.")
        return value


settings = Settings()
