from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # --- Plugin selection (change these to swap implementations) ---
    TRACER_PLUGIN: str = "bkt"
    GENERATOR_PLUGIN: str = "groq"
    EMBEDDER_PLUGIN: str = "minilm"
    RECOMMENDER_PLUGIN: str = "vector"

    # --- Infrastructure ---
    POSTGRES_URL: str = Field(..., description="PostgreSQL connection string")
    MONGO_URL: str = Field(..., description="MongoDB connection string")

    # --- External APIs ---
    GROQ_API_KEY: str = Field(default="")
    OPENAI_API_KEY: str = Field(default="")
    GEMINI_API_KEY: str = Field(default="")
    CLAUDE_API_KEY: str = Field(default="")
    YOUTUBE_API_KEY: str = Field(default="", description="YouTube Data API v3 key for video seeding")

    # --- BKT tuning ---
    BKT_P_INIT: float = 0.1
    BKT_P_LEARN: float = 0.3
    BKT_P_SLIP: float = 0.1
    BKT_P_GUESS: float = 0.25

    ENVIRONMENT: str = Field(default="development", description="'production' requires INTERNAL_API_KEY")
    CORS_ORIGINS: str = Field(default="", description="Comma-separated browser origins; the backend calls server-to-server")
    INGESTION_ALLOWED_HOSTS: str = Field(
        default="res.cloudinary.com",
        description="Comma-separated hosts textbooks may be downloaded from",
    )
    INTERNAL_API_KEY: str = Field(default="", description="Set to require X-API-Key header on all endpoints")
    AI_SERVICE_URL: str = Field(default="http://localhost:8000", description="AI Engine service URL")
    MASTERY_THRESHOLD: float = 0.70
    RECOMMENDATION_LIMIT: int = 5

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def bkt_params(self) -> dict:
        return {
            "p_init": self.BKT_P_INIT,
            "p_learn": self.BKT_P_LEARN,
            "p_slip": self.BKT_P_SLIP,
            "p_guess": self.BKT_P_GUESS,
        }
