import os
import time
import pandas as pd
from auth import get_services
from customizer import get_resume_text, customize_resume
from doc_handler import create_customized_pdf
from mailer import send_application
from tracker import init_sheet, log_sent, get_all_logs
from reply_checker import check_replies
import config

def run_campaign(log_callback=None):
    """
    Main orchestration function to run the resume customization and bulk application campaign.
    Can accept a log_callback function to stream logs in real-time.
    """
    def log(msg):
        text = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(text)
        if log_callback:
            try:
                log_callback(text)
            except:
                pass

    log("Starting Job Application Campaign Cycle...")
    
    # 1. Authenticate with Google
    try:
        log("Authenticating with Google APIs...")
        services = get_services()
        log("Authentication successful!")
    except Exception as e:
        log(f"CRITICAL ERROR: Google authentication failed: {e}")
        return False

    # 2. Initialize tracking spreadsheet
    try:
        log("Initializing tracking spreadsheet headers...")
        init_sheet(services["sheets"])
    except Exception as e:
        log(f"CRITICAL ERROR: Failed to initialize Google Sheet tracker: {e}")
        return False

    # 3. Read jobs queue CSV
    csv_file = "jobs.csv"
    if not os.path.exists(csv_file):
        log(f"Creating a template '{csv_file}' because it does not exist...")
        # Write template headers and sample rows
        template_df = pd.DataFrame(
            columns=["company", "role", "jd", "hr_email"],
            data=[
                ["Test Company", "AI Internship", "Looking for someone with Python, Machine Learning, and NLP skills.", "youremail@example.com"]
            ]
        )
        template_df.to_csv(csv_file, index=False)
        log(f"Template '{csv_file}' created. Please update it with real job details.")
        return False

    try:
        df = pd.read_csv(csv_file)
    except Exception as e:
        log(f"CRITICAL ERROR: Failed to read '{csv_file}': {e}")
        return False

    # Filter out rows that are empty or missing details
    df = df.dropna(subset=["company", "role", "hr_email"])

    # Sync queue with historical logs in Google Sheets to remove already applied companies
    try:
        log("Syncing queue with Google Sheets to remove already applied jobs...")
        existing_logs = get_all_logs(services["sheets"])
        applied_set = set()
        for log_row in existing_logs:
            c = str(log_row.get("Company", "")).strip().lower()
            r = str(log_row.get("Role", "")).strip().lower()
            if c and r:
                applied_set.add((c, r))
        
        clean_rows = []
        skipped_count = 0
        for idx, row in df.iterrows():
            c = str(row["company"]).strip().lower()
            r = str(row["role"]).strip().lower()
            if (c, r) in applied_set:
                skipped_count += 1
                log(f"  Skipping {row['company']} - {row['role']} (Already applied)")
            else:
                clean_rows.append(row)
                
        if skipped_count > 0:
            df = pd.DataFrame(clean_rows) if clean_rows else pd.DataFrame(columns=df.columns)
            df.to_csv(csv_file, index=False)
            log(f"[OK] Removed {skipped_count} already-applied jobs from {csv_file}.")
        else:
            log("[OK] Queue is already in sync with Google Sheets (no duplicates).")
    except Exception as e:
        log(f"Warning: Failed to sync queue with Google Sheets: {e}")

    total_jobs = len(df)
    log(f"Found {total_jobs} job applications in the queue.")

    if total_jobs == 0:
        log("Queue is empty. No applications to process.")
        return True

    # 4. Fetch the base resume content
    try:
        log(f"Reading base resume document (ID: {config.BASE_RESUME_DOC_ID})...")
        resume_text = get_resume_text(services["docs"], config.BASE_RESUME_DOC_ID)
        log(f"Base resume loaded successfully ({len(resume_text)} characters).")
    except Exception as e:
        log(f"CRITICAL ERROR: Failed to load base resume: {e}")
        return False

    # 5. Process each job
    sent_count = 0
    consecutive_429_failures = 0
    
    for idx, row in df.iterrows():
        # Check if stop has been requested by the user
        if getattr(config, "SHOULD_STOP", False):
            log("Campaign execution stopped by user request.")
            config.SHOULD_STOP = False
            break

        if sent_count >= config.DAILY_LIMIT:
            log(f"Daily application limit ({config.DAILY_LIMIT}) reached. Stopping run.")
            break

        if consecutive_429_failures >= 2:
            log("[CRITICAL] Campaign automatically halted due to 2 consecutive API rate limit failures (429).")
            log("Please check if your GEMINI_API_KEY is valid (normally starts with 'AIzaSy'), has proper quota, or wait for rate limits to reset.")
            break

        job = {
            "company": str(row["company"]).strip(),
            "role": str(row["role"]).strip(),
            "jd": str(row.get("jd", "")).strip(),
            "hr_email": str(row["hr_email"]).strip()
        }

        log(f"\n--- Processing Application {sent_count + 1}/{min(total_jobs, config.DAILY_LIMIT)} ---")
        log(f"Target: {job['role']} at {job['company']} ({job['hr_email']})")

        try:
            # Step A: Customize with Claude/Gemini
            log("Asking AI to customize resume and write cover letter...")
            edits = customize_resume(resume_text, job)
            log("[OK] Customizations generated successfully.")

            # Step B: Create customized PDF
            log("Duplicating base resume and creating custom PDF...")
            pdf_bytes = create_customized_pdf(services["docs"], services["drive"], job, edits)
            log("[OK] PDF resume generated successfully.")

            # Step C: Send Email
            log("Sending email application via Gmail...")
            msg_id = send_application(services["gmail"], job, edits["cover_letter_body"], pdf_bytes)
            log("[OK] Email sent!")

            # Step D: Log in Tracking Sheet
            log("Logging application to Google Sheets tracker...")
            log_sent(services["sheets"], job, msg_id)
            log("[OK] Logged to Google Sheets.")

            # Remove from jobs.csv immediately to keep queue updated
            try:
                if os.path.exists(csv_file):
                    current_df = pd.read_csv(csv_file)
                    match_mask = (
                        (current_df["company"].astype(str).str.strip() == job["company"]) &
                        (current_df["role"].astype(str).str.strip() == job["role"]) &
                        (current_df["hr_email"].astype(str).str.strip() == job["hr_email"])
                    )
                    if match_mask.any():
                        matching_indices = current_df[match_mask].index
                        current_df = current_df.drop(matching_indices[0])
                        current_df.to_csv(csv_file, index=False)
                        log(f"[OK] Removed {job['company']} from the queue CSV.")
                    else:
                        log(f"Warning: Could not find {job['company']} in queue CSV to remove it.")
            except Exception as csv_err:
                log(f"Warning: Failed to update queue CSV: {csv_err}")

            sent_count += 1
            consecutive_429_failures = 0
            
            # Delay between sends to mimic human behavior and avoid anti-spam flags
            if sent_count < min(total_jobs, config.DAILY_LIMIT):
                log(f"Waiting {config.DELAY_BETWEEN_EMAILS}s before next application to prevent spam triggers...")
                time.sleep(config.DELAY_BETWEEN_EMAILS)

        except Exception as e:
            log(f"[FAIL] Failed to apply for {job['company']}: {e}")
            if "429" in str(e) or "Too Many Requests" in str(e):
                consecutive_429_failures += 1
            else:
                consecutive_429_failures = 0
            log("Waiting 5 seconds before moving to the next job in the queue...")
            time.sleep(5)
            continue

    log(f"\nCompleted run. Total applications sent: {sent_count}.")
    
    # 6. Check for recruiter replies at the end of the run
    try:
        log("Initiating inbox reply scanner...")
        check_replies(services["gmail"], services["sheets"])
        log("Reply scanning complete.")
    except Exception as e:
        log(f"Warning: Reply scanner failed: {e}")

    log("Orchestrator campaign cycle finished.")
    return True

if __name__ == "__main__":
    run_campaign()
