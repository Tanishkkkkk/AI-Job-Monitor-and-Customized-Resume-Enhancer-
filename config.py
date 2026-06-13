import os

# Try to load environment variables from a .env file in the workspace
try:
    with open(".env", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                parts = line.split("=", 1)
                if len(parts) == 2:
                    key, val = parts
                    os.environ[key.strip()] = val.strip().strip('"').strip("'")
except FileNotFoundError:
    pass

# Google API Assets
BASE_RESUME_DOC_ID = os.getenv("BASE_RESUME_DOC_ID", "YOUR_GOOGLE_DOC_ID_HERE")
CUSTOMIZED_FOLDER_ID = os.getenv("CUSTOMIZED_FOLDER_ID", "YOUR_DRIVE_FOLDER_ID_HERE")
TRACKING_SHEET_ID = os.getenv("TRACKING_SHEET_ID", "YOUR_GOOGLE_SHEET_ID_HERE")

# API Keys and Models
# Google Gemini credentials
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "YOUR_GEMINI_API_KEY_HERE")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Orchestration Settings
DAILY_LIMIT = int(os.getenv("DAILY_LIMIT", "100"))
DELAY_BETWEEN_EMAILS = int(os.getenv("DELAY_BETWEEN_EMAILS", "30"))
KEEP_DOC_COPY = os.getenv("KEEP_DOC_COPY", "True").lower() in ("true", "1", "yes")

# User Personal Branding Profile
YOUR_NAME = os.getenv("YOUR_NAME", "Your Name")
YOUR_PHONE = os.getenv("YOUR_PHONE", "+91-XXXXXXXXXX")
YOUR_LINKEDIN = os.getenv("YOUR_LINKEDIN", "linkedin.com/in/yourprofile")
YOUR_COLLEGE = os.getenv("YOUR_COLLEGE", "Your College Name")

# Execution State Flags
SHOULD_STOP = False
