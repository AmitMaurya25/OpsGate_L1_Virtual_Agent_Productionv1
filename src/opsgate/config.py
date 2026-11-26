import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "OpsGate L1 Virtual Agent"
    sqlite_db_path: str = os.getenv("SQLITE_DB_PATH", "data/opsgate_datacenter.db")
    kb_seed_path: str = os.getenv("KB_SEED_PATH", "data/kb_seed.json")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    smtp_host: str = os.getenv("SMTP_HOST", "smtp.office365.com").strip()
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "").strip()
    smtp_password: str = os.getenv("SMTP_PASSWORD", "").strip()


settings = Settings()
