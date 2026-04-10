import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Get the backend directory for absolute paths
_BACKEND_DIR = Path(__file__).parent.parent.parent
_WORKSPACE_DIR = _BACKEND_DIR.parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "Madnis Media"
    APP_ENV: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "your-secret-key-here"
    API_KEY_HEADER: str = "X-API-Key"

    HOST: str = "0.0.0.0"
    PORT: int = 8000

    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""
    SUPABASE_SERVICE_KEY: str = ""

    # Keep existing Pydantic-AI settings for text-based agents
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    OPENAI_MODEL: str = "gpt-4-turbo-preview"

    STORAGE_TYPE: str = "local"
    STORAGE_PATH: str = "./storage"
    STORAGE_URL: str = (
        ""  # Base URL for serving storage files (e.g., http://localhost:8000/storage)
    )
    SUPABASE_STORAGE_BUCKET: str = "assets"

    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # ==========================================================================
    # AI Provider Configuration (FitCheck AI format for image generation/vision)
    # ==========================================================================

    # Default AI Provider (gemini, openai, custom)
    AI_DEFAULT_PROVIDER: str = "custom"

    # Gemini Provider
    AI_GEMINI_API_URL: str = "https://generativelanguage.googleapis.com/v1beta"
    AI_GEMINI_API_KEY: str | None = None
    AI_GEMINI_CHAT_MODEL: str = "gemini-3-flash-preview"
    AI_GEMINI_VISION_MODEL: str = "gemini-3-flash-preview"
    AI_GEMINI_IMAGE_MODEL: str = "gemini-3.1-flash-image"

    # OpenAI Provider
    AI_OPENAI_API_URL: str = "https://api.openai.com/v1"
    AI_OPENAI_API_KEY: str | None = None
    AI_OPENAI_CHAT_MODEL: str = "gpt-4o"
    AI_OPENAI_VISION_MODEL: str = "gpt-4o"
    AI_OPENAI_IMAGE_MODEL: str = "dall-e-3"

    # Custom Proxy (e.g., local proxy at localhost:8317)
    AI_CUSTOM_API_URL: str = "http://localhost:8317/v1"
    AI_CUSTOM_API_KEY: str | None = None
    AI_CUSTOM_CHAT_MODEL: str = "gemini-3-flash-preview"
    AI_CUSTOM_VISION_MODEL: str = "gemini-3-flash-preview"
    AI_CUSTOM_IMAGE_MODEL: str = "gemini-3.1-flash-image"

    # Timeouts and connection pools
    AI_CONNECT_TIMEOUT: float = 5.0
    AI_READ_TIMEOUT: float = 120.0
    AI_WRITE_TIMEOUT: float = 30.0
    AI_POOL_TIMEOUT: float = 10.0
    AI_CONNECTION_POOL_MAX_CONNECTIONS: int = 100
    AI_CONNECTION_POOL_MAX_KEEPALIVE: int = 20

    # Timeout for pydantic-ai agent calls (text generation)
    # Set high enough for complex prompts but low enough to detect hangs
    AI_AGENT_CALL_TIMEOUT: float = 180.0

    # Per-phase agent timeouts (fall back to AI_AGENT_CALL_TIMEOUT when unset)
    AI_AGENT_IDEATION_TIMEOUT: float = 60.0
    AI_AGENT_SCRIPT_TIMEOUT: float = 300.0
    AI_AGENT_QC_TIMEOUT: float = 120.0

    # ======================================================================
    # Media Generation Providers (Video / Audio / Assembly)
    # ======================================================================

    VIDEO_PROVIDER_API_URL: str | None = None
    VIDEO_PROVIDER_API_KEY: str | None = None
    VIDEO_PROVIDER_MODEL: str = "veo-2"
    VIDEO_PROVIDER_FALLBACK_API_URL: str | None = None
    VIDEO_PROVIDER_FALLBACK_API_KEY: str | None = None

    VEO3_API_URL: str | None = None
    VEO3_API_KEY: str | None = None

    AUDIO_TTS_API_URL: str | None = None
    AUDIO_TTS_API_KEY: str | None = None
    AUDIO_TTS_VOICE: str = "alloy"

    ELEVENLABS_API_KEY: str | None = None
    ELEVENLABS_TTS_API_URL: str = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    ELEVENLABS_SFX_API_URL: str | None = None
    ELEVENLABS_VOICE_ID: str | None = None
    ELEVENLABS_MODEL_ID: str = "eleven_multilingual_v2"

    AUDIO_MUSIC_API_URL: str | None = None
    AUDIO_MUSIC_API_KEY: str | None = None

    SUNO_API_URL: str | None = None
    SUNO_API_KEY: str | None = None

    AUDIO_SFX_API_URL: str | None = None
    AUDIO_SFX_API_KEY: str | None = None

    ASSEMBLY_API_URL: str | None = None
    ASSEMBLY_API_KEY: str | None = None
    ASSEMBLY_USE_LOCAL_FFMPEG: bool = True
    ASSEMBLY_FFMPEG_BIN: str = "ffmpeg"
    ASSEMBLY_FFPROBE_BIN: str = "ffprobe"
    ASSEMBLY_TRANSITION_DURATION: float = 0.35
    ASSEMBLY_MUSIC_DUCK_THRESHOLD: float = 0.02
    ASSEMBLY_MUSIC_DUCK_RATIO: float = 8.0

    # Failover timeout for video generation provider cascade
    VIDEO_FAILOVER_TIMEOUT: float = 20.0

    # ======================================================================
    # Pipeline Thresholds & QC Configuration
    # ======================================================================

    # QC Toggle - when False, skip QC evaluation entirely for faster generation
    QC_ENABLED: bool = False
    PROJECT_DEFAULT_QC_REQUIRED: bool = False
    PROJECT_DEFAULT_REQUIRE_APPROVAL: bool = False

    # Ideation confidence threshold (0.0-1.0)
    IDEATION_CONFIDENCE_THRESHOLD: float = 0.7

    # QC score thresholds (0-100)
    QC_FRAME_MIN_SCORE: int = 60
    QC_VIDEO_MIN_SCORE: int = 50

    # Retry configuration
    PIPELINE_MAX_RETRIES: int = 3
    PIPELINE_RETRY_BASE_DELAY: float = 2.0
    PIPELINE_RETRY_MAX_DELAY: float = 60.0
    PIPELINE_IMAGE_CONCURRENCY: int = 4
    PIPELINE_VIDEO_CONCURRENCY: int = 3
    PIPELINE_AUDIO_CONCURRENCY: int = 6
    PIPELINE_SHOT_EXPANSION_CONCURRENCY: int = 3

    # Overall pipeline timeout (seconds) – the entire phase iteration loop
    # is wrapped in asyncio.wait_for() with this value.  Default: 1 hour.
    PIPELINE_OVERALL_TIMEOUT: float = 3600.0

    # Auto-resume on startup
    PIPELINE_AUTO_RESUME_ON_STARTUP: bool = True

    # Legacy global auto-approve flag. Per-project require_approval now controls
    # human gates, but this remains a compatibility override.
    PIPELINE_AUTO_APPROVE_CHECKPOINTS: bool = False

    # ======================================================================
    # Logging Configuration
    # ======================================================================

    LOG_FILE_ENABLED: bool = False
    LOG_FILE_PATH: str = str((_WORKSPACE_DIR / "logs" / "app.log").resolve())
    LOG_SESSION_FILE_ENABLED: bool = True
    LOG_SESSIONS_DIR: str = str((_WORKSPACE_DIR / "logs").resolve())
    LOG_FILE_MAX_BYTES: int = 10_000_000  # 10 MB
    LOG_FILE_BACKUP_COUNT: int = 5
    LOG_FILE_LEVEL: str = "INFO"
    LOG_DEFAULT_MODE: str = "concise"
    LOG_REQUEST_SLOW_MS: int = 2000
    LOG_TRACEBACK_MODE: str = "concise"  # "concise" or "verbose"
    LOG_TRACEBACK_MAX_FRAMES: int = 10  # 0 = unlimited
    LOG_TRACEBACK_SHOW_LOCALS: bool = False

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [origin.strip() for origin in v.split(",")]
        return v

    @model_validator(mode="after")
    def validate_security_defaults(self) -> "Settings":
        if self.SECRET_KEY in ("your-secret-key-here", "changeme", "secret", ""):
            if self.APP_ENV == "production":
                raise ValueError("SECRET_KEY must be set to a strong random value in production")
        if self.APP_ENV == "production" and not self.SUPABASE_URL:
            raise ValueError("SUPABASE_URL must be configured in production")
        if self.APP_ENV == "production" and not self.SUPABASE_KEY:
            raise ValueError("SUPABASE_KEY must be configured in production")
        return self

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_local_logging_simplified(self) -> bool:
        return not self.is_production

    @property
    def database_url(self) -> str:
        if self.SUPABASE_URL:
            return self.SUPABASE_URL
        return ""

    @property
    def cors_origins_list(self) -> list[str]:
        return self.CORS_ORIGINS


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
