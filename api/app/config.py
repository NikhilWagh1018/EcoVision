from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg2://ecovision:ecovision@localhost:5432/ecovision"
    storage_dir: str = "./storage"
    model_dir: str = "./weights"
    spot_merge_radius_m: float = 15
    verify_max_distance_m: float = 25
    verify_max_time_gap_s: float = 600
    verify_phash_min_distance: int = 6
    verify_phash_own_spot_min_distance: int = 2
    verify_min_orb_inliers: int = 15
    confidence_threshold: float = 0.60
    # Reports one phone can send per day (stops one person flooding the map). 0 switches the limit off.
    daily_report_limit: int = 5
    clean_coverage_pct: float = 5
    # Coverage at or above this is "severe". A starting guess, not yet checked against field data.
    severe_coverage_pct: float = 30
    # False: a person decides every cleanup. Turn on only after the coverage model is validated.
    model_auto_verdict: bool = False
    # Deployed website addresses allowed to call the API, comma-separated (no trailing slash).
    # Example: https://ecovision-map.pages.dev,https://ecovision-field.pages.dev
    cors_origins: str = ""
    # Optional regex for preview URLs, e.g. https://.*\.pages\.dev
    cors_origin_regex: str = ""
    # Public photo hosting on Supabase Storage (free tier, no card). Leave empty to keep photos in the database only.
    # SUPABASE_URL=https://<project>.supabase.co  SUPABASE_SERVICE_KEY=<secret key>  (the bucket must be public)
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "garbage-photos"
    # Secret for the moderator console (#/moderate). Empty switches moderation off. Use a long random string.
    moderator_token: str = ""
    # Address of the deployed website, used by the shareable /share/<spot> link to send people to the map.
    public_site_url: str = ""

    @field_validator("database_url")
    @classmethod
    def _use_psycopg2_driver(cls, v: str) -> str:
        # Neon/Render hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver named.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg2://" + v[len(prefix):]
        return v


settings = Settings()
