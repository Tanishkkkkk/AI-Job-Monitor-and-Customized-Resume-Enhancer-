from datetime import datetime
import config

HEADERS = ["Company", "Role", "HR Email", "Sent At", "Gmail Message ID", "Status", "Reply Received", "Reply Snippet"]

def init_sheet(sheets_service):
    """
    Initializes the Google Sheet with headers if they do not already exist.
    """
    if not config.TRACKING_SHEET_ID or config.TRACKING_SHEET_ID == "YOUR_GOOGLE_SHEET_ID_HERE":
        raise ValueError("TRACKING_SHEET_ID is not configured in config.py or .env")
        
    try:
        # Check if first cell already has content to avoid overwriting existing data
        result = sheets_service.spreadsheets().values().get(
            spreadsheetId=config.TRACKING_SHEET_ID,
            range="Sheet1!A1:H1"
        ).execute()
        
        rows = result.get("values", [])
        if not rows or not rows[0]:
            print("Tracking sheet is empty. Initializing headers...")
            sheets_service.spreadsheets().values().update(
                spreadsheetId=config.TRACKING_SHEET_ID,
                range="Sheet1!A1",
                valueInputOption="USER_ENTERED",
                body={"values": [HEADERS]}
            ).execute()
        else:
            print("Tracking sheet already initialized.")
    except Exception as e:
        print(f"Error checking tracking sheet (attempting default write to A1): {e}")
        try:
            sheets_service.spreadsheets().values().update(
                spreadsheetId=config.TRACKING_SHEET_ID,
                range="A1",
                valueInputOption="USER_ENTERED",
                body={"values": [HEADERS]}
            ).execute()
        except Exception as ex:
            raise Exception(f"Failed to initialize Google Sheet: {ex}. Please verify your TRACKING_SHEET_ID and API permissions.")

def log_sent(sheets_service, job, gmail_message_id):
    """
    Appends a new sent email application row to the tracking sheet.
    """
    row = [
        job["company"],
        job["role"],
        job["hr_email"],
        datetime.now().strftime("%Y-%m-%d %H:%M"),
        gmail_message_id,
        "Sent",
        "No",
        ""
    ]
    print(f"Logging application to Google Sheets for {job['company']}...")
    try:
        sheets_service.spreadsheets().values().append(
            spreadsheetId=config.TRACKING_SHEET_ID,
            range="Sheet1!A1",
            valueInputOption="USER_ENTERED",
            body={"values": [row]}
        ).execute()
        print("Logged successfully.")
    except Exception as e:
        print(f"Warning: Failed to log application to Google Sheets: {e}")

def get_all_logs(sheets_service):
    """
    Retrieves all application logs from the Google Sheet.
    Returns a list of dictionaries.
    """
    if not config.TRACKING_SHEET_ID or config.TRACKING_SHEET_ID == "YOUR_GOOGLE_SHEET_ID_HERE":
        return []
        
    try:
        result = sheets_service.spreadsheets().values().get(
            spreadsheetId=config.TRACKING_SHEET_ID,
            range="Sheet1!A1:H1000"
        ).execute()
        
        rows = result.get("values", [])
        if len(rows) <= 1:
            return []
            
        headers = rows[0]
        logs = []
        for row in rows[1:]:
            # Handle rows that might have fewer values than headers
            padded_row = row + [""] * (len(headers) - len(row))
            logs.append(dict(zip(headers, padded_row)))
        return logs
    except Exception as e:
        print(f"Error fetching logs from Google Sheets: {e}")
        return []

def reset_sheet(sheets_service):
    """
    Clears all content in Sheet1 of the tracking sheet and re-initializes headers.
    """
    if not config.TRACKING_SHEET_ID or config.TRACKING_SHEET_ID == "YOUR_GOOGLE_SHEET_ID_HERE":
        raise ValueError("TRACKING_SHEET_ID is not configured in config.py or .env")
        
    try:
        # Clear the entire sheet (range Sheet1!A1:Z1000)
        sheets_service.spreadsheets().values().clear(
            spreadsheetId=config.TRACKING_SHEET_ID,
            range="Sheet1!A1:Z1000"
        ).execute()
        
        # Re-initialize the headers
        init_sheet(sheets_service)
        print("Tracking sheet reset and re-initialized successfully.")
    except Exception as e:
        raise Exception(f"Failed to reset Google Sheet: {e}")
