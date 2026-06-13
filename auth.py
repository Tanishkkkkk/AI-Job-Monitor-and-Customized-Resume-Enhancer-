import os
import pickle
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# Define Google API access scopes
SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
    "https://mail.google.com/",
    "https://www.googleapis.com/auth/spreadsheets"
]

def get_services():
    """
    Authenticates the user with Google APIs and returns client services for
    Docs, Drive, Gmail, and Sheets.
    Caches token in token.pickle to avoid re-authentication.
    """
    creds = None
    token_path = "token.pickle"
    
    # Load cached credentials if they exist
    if os.path.exists(token_path):
        with open(token_path, "rb") as f:
            creds = pickle.load(f)
            
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("Credentials expired. Refreshing token...")
            try:
                creds.refresh(Request())
                with open(token_path, "wb") as f:
                    pickle.dump(creds, f)
            except Exception as e:
                print(f"Failed to refresh token: {e}. Re-authenticating...")
                creds = None
                
        if not creds:
            print("No cached token found or refresh failed. Starting OAuth flow...")
            if not os.path.exists("credentials.json"):
                raise FileNotFoundError(
                    "credentials.json not found. Please place your Google OAuth Client secrets file in the project root."
                )
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
            
            # Save the credentials for the next run
            with open(token_path, "wb") as f:
                pickle.dump(creds, f)
                
    # Build and return the services
    return {
        "docs":   build("docs",   "v1", credentials=creds),
        "drive":  build("drive",  "v3", credentials=creds),
        "gmail":  build("gmail",  "v1", credentials=creds),
        "sheets": build("sheets", "v4", credentials=creds),
    }
