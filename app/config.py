from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    MONGO_URI: str = "mongodb://localhost:27017"
    DB_NAME: str = "autosuite"
    USE_MOCK_DB: bool = False
    JWT_SECRET: str = "dev-secret-change-me"
    PUBLIC_WEB_URL: str = "http://localhost:3000"
    CORS_ORIGINS: str = "http://localhost:3000"
    DEMO_MODE: bool = True
    SEED_DEMO: bool = True

    COMPANY_NAME: str = "Volt Motors Abuja"
    COMPANY_PHONE: str = "+234 800 000 0000"
    COMPANY_WHATSAPP: str = "2348000000000"
    COMPANY_ADDRESS: str = "Plot 10, Kado District, Abuja"
    COMPANY_MAPS_URL: str = "https://maps.google.com/?q=Kado+Abuja"

    RESEND_API_KEY: str = ""
    RESEND_FROM: str = "Volt Motors <onboarding@resend.dev>"

    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""
    TWILIO_SMS_SENDER: str = ""  # registered alphanumeric sender for Nigeria, e.g. VOLTMOTORS (falls back to TWILIO_FROM_NUMBER)
    TWILIO_WA_FROM: str = ""
    WHATSAPP_ENABLED: bool = True  # also send every text message on WhatsApp when TWILIO_WA_FROM is set  # e.g. whatsapp:+14155238886 (sandbox); used for messages when no SMS number is set

    FCM_PROJECT_ID: str = ""
    FCM_SERVICE_ACCOUNT_JSON: str = ""

    CLOUDINARY_URL: str = ""
    PUBLIC_API_URL: str = "http://localhost:8000"

    ALERT_CALL_SECONDS: int = 120
    ALERT_ESCALATE_SECONDS: int = 300

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
