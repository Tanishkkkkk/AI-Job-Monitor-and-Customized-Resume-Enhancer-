import config
from tracker import get_all_logs

def get_all_logs_raw(sheets_service):
    """
    Helper to get spreadsheet rows along with their index (0-indexed based on logs).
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
        for i, row in enumerate(rows[1:]):
            # Pad row if some fields are empty
            padded_row = row + [""] * (len(headers) - len(row))
            logs.append((i, dict(zip(headers, padded_row))))
        return logs
    except Exception as e:
        print(f"Error fetching raw logs: {e}")
        return []

def check_replies(gmail_service, sheets_service):
    """
    Checks Gmail for recruiter replies using the Gmail thread ID.
    If a reply is found from the HR email address, updates the tracking sheet.
    """
    print("Scanning Gmail for recruiter replies...")
    logs = get_all_logs_raw(sheets_service)
    
    replies_count = 0
    for idx, row in logs:
        # Skip if reply is already marked
        if row.get("Reply Received") == "Yes":
            continue
            
        message_id = row.get("Gmail Message ID")
        hr_email = row.get("HR Email")
        company = row.get("Company")
        
        if not message_id or not hr_email:
            continue
            
        print(f"Checking thread for application to {company} ({hr_email})...")
        try:
            # 1. Fetch original message details to get the threadId
            msg_detail = gmail_service.users().messages().get(
                userId="me", id=message_id, format="minimal"
            ).execute()
            
            thread_id = msg_detail.get("threadId")
            if not thread_id:
                continue
                
            # 2. Fetch the thread containing all messages
            thread = gmail_service.users().threads().get(
                userId="me", id=thread_id
            ).execute()
            
            messages = thread.get("messages", [])
            reply_found = False
            reply_snippet = ""
            
            # 3. Scan messages in thread for recruiter replies
            for msg in messages:
                # Skip the original message we sent
                if msg.get("id") == message_id:
                    continue
                    
                # Extract headers to check the "From" field
                payload = msg.get("payload", {})
                headers = payload.get("headers", [])
                sender = ""
                for header in headers:
                    if header.get("name") == "From":
                        sender = header.get("value")
                        break
                
                # Check if the message is from the HR email
                if hr_email.lower() in sender.lower():
                    reply_found = True
                    reply_snippet = msg.get("snippet", "")
                    break
            
            # 4. If reply is found, update spreadsheet row
            if reply_found:
                print(f"[REPLY] Reply detected from {company} ({hr_email})!")
                sheet_row_num = idx + 2  # +1 for header, +1 for 1-based indexing in sheets
                
                # Update "Status", "Reply Received", "Reply Snippet" columns
                # F is Status, G is Reply Received, H is Reply Snippet
                sheets_service.spreadsheets().values().update(
                    spreadsheetId=config.TRACKING_SHEET_ID,
                    range=f"Sheet1!F{sheet_row_num}:H{sheet_row_num}",
                    valueInputOption="USER_ENTERED",
                    body={"values": [["Replied", "Yes", reply_snippet[:300]]]}
                ).execute()
                replies_count += 1
                
        except Exception as e:
            print(f"  Error checking replies for {company}: {e}")
            
    print(f"Reply scanning cycle finished. Updated {replies_count} records.")
    return replies_count
