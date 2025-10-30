from typing import Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        env_prefix='TELEGRAM_',
        extra='ignore'
    )
    
    bot_token: Optional[str] = None
    admin_id: Optional[int] = None

    public_webapp_url: str = "https://your-domain.com/miniapp/index.html"

    timezone_name: str = "Europe/Amsterdam"
    deadline_format: str = '%Y-%m-%d %H:%M'
    log_level: str = 'INFO'
    db_path: str = 'groupbuy.db'

    @model_validator(mode='after')
    def validate_required_settings(self) -> 'Settings':
        if self.bot_token is None:
            raise ValueError('BOT_TOKEN is required but not set. Add TELEGRAM_BOT_TOKEN to .env or environment variables.')
        if self.admin_id is None:
            raise ValueError('ADMIN_ID is required but not set. Add TELEGRAM_ADMIN_ID to .env or environment variables (get your ID from @userinfobot).')
        return self  # Success: Return the instance

settings = Settings()