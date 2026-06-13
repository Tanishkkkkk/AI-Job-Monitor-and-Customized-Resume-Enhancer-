import os
import csv
import threading
from flask import Flask, render_template, jsonify, request
import pandas as pd

from auth import get_services
from tracker import get_all_logs, reset_sheet
from reply_checker import check_replies
from main import run_campaign
import config

app = Flask(__name__)

# Global state for background tasks and logs
background_thread = None
current_action = None  # "campaign", "scanning", or None
execution_logs = []

def append_log(message):
    execution_logs.append(message)
    # Keep last 500 logs to prevent memory bloat
    if len(execution_logs) > 500:
        execution_logs.pop(0)

def run_campaign_worker():
    global current_action
    append_log("[SYSTEM] Starting campaign in background...")
    try:
        run_campaign(log_callback=append_log)
        append_log("[SYSTEM] Campaign execution finished.")
    except Exception as e:
        append_log(f"[SYSTEM ERROR] Failed to run campaign: {e}")
    finally:
        current_action = None

def run_scan_worker():
    global current_action
    append_log("[SYSTEM] Starting inbox reply scan in background...")
    try:
        services = get_services()
        replies_found = check_replies(services["gmail"], services["sheets"])
        append_log(f"[SYSTEM] Reply scan complete. Found {replies_found} new replies.")
    except Exception as e:
        append_log(f"[SYSTEM ERROR] Failed to run reply scan: {e}")
    finally:
        current_action = None

# --- Web UI Routes and Endpoints ---
@app.route("/")
def index():
    return render_template("index.html")

# --- REST API Endpoints ---

@app.route("/api/status", methods=["GET"])
def api_status():
    """
    Returns the status of background executions and Google Authentication.
    """
    auth_status = "Connected" if os.path.exists("token.pickle") else "Disconnected"
    return jsonify({
        "status": "busy" if current_action else "idle",
        "action": current_action,
        "auth": auth_status,
        "stopping": getattr(config, "SHOULD_STOP", False)
    })

@app.route("/api/logs", methods=["GET"])
def api_logs():
    """
    Returns current list of execution logs.
    """
    return jsonify({
        "logs": execution_logs
    })

@app.route("/api/logs/clear", methods=["POST"])
def api_clear_logs():
    global execution_logs
    execution_logs = []
    return jsonify({"success": True})

@app.route("/api/applications", methods=["GET"])
def api_applications():
    """
    Fetches all application logs from the Google Sheet.
    """
    try:
        services = get_services()
        logs = get_all_logs(services["sheets"])
        return jsonify({
            "success": True,
            "applications": logs
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        })

@app.route("/api/queue", methods=["GET", "POST"])
def api_queue():
    """
    GET: Returns list of jobs in jobs.csv queue.
    POST: Appends a new job to jobs.csv queue.
    """
    csv_path = "jobs.csv"
    
    # Initialize CSV if it doesn't exist
    if not os.path.exists(csv_path):
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["company", "role", "jd", "hr_email"])

    if request.method == "GET":
        try:
            df = pd.read_csv(csv_path)
            # Fill NaNs with empty string
            df = df.fillna("")
            jobs = df.to_dict(orient="records")
            return jsonify({
                "success": True,
                "queue": jobs
            })
        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e)
            })

    elif request.method == "POST":
        data = request.json
        company = data.get("company", "").strip()
        role = data.get("role", "").strip()
        jd = data.get("jd", "").strip()
        hr_email = data.get("hr_email", "").strip()

        if not company or not role or not hr_email:
            return jsonify({
                "success": False,
                "error": "Company, Role, and HR Email are required."
            }), 400

        try:
            with open(csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([company, role, jd, hr_email])
            return jsonify({
                "success": True,
                "message": f"Job for {company} added to queue successfully."
            })
        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e)
            })

@app.route("/api/queue/delete", methods=["POST"])
def api_queue_delete():
    """
    Deletes a job from the queue (jobs.csv) by matching company and role.
    """
    data = request.json
    company = str(data.get("company", "")).strip()
    role = str(data.get("role", "")).strip()
    
    if not company or not role:
        return jsonify({"success": False, "error": "Company and Role are required to identify the job."}), 400
        
    csv_path = "jobs.csv"
    if not os.path.exists(csv_path):
        return jsonify({"success": False, "error": "Queue CSV file does not exist."}), 400
        
    try:
        df = pd.read_csv(csv_path)
        # Match case-insensitively and strip whitespace
        match_mask = (
            (df["company"].astype(str).str.strip().str.lower() == company.lower()) &
            (df["role"].astype(str).str.strip().str.lower() == role.lower())
        )
        
        if not match_mask.any():
            return jsonify({"success": False, "error": "Job not found in queue."}), 404
            
        # Drop the first match
        matching_indices = df[match_mask].index
        df = df.drop(matching_indices[0])
        
        # Save back
        df.to_csv(csv_path, index=False)
        return jsonify({"success": True, "message": f"Successfully removed {company} from the queue."})
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to delete job: {e}"}), 500

@app.route("/api/run", methods=["POST"])
def api_run():
    """
    Triggers the bulk customizer and mailer campaign loop in the background.
    """
    global background_thread, current_action
    if current_action:
        return jsonify({
            "success": False,
            "error": f"Backend is currently busy with action: {current_action}"
        }), 400

    current_action = "campaign"
    execution_logs.clear()
    config.SHOULD_STOP = False
    
    background_thread = threading.Thread(target=run_campaign_worker)
    background_thread.daemon = True
    background_thread.start()
    
    return jsonify({
        "success": True,
        "message": "Customization & Mailer Campaign triggered in background."
    })

@app.route("/api/scan", methods=["POST"])
def api_scan():
    """
    Triggers the email reply scan check in the background.
    """
    global background_thread, current_action
    if current_action:
        return jsonify({
            "success": False,
            "error": f"Backend is currently busy with action: {current_action}"
        }), 400

    current_action = "scanning"
    append_log("[SYSTEM] Initializing manual reply scan...")
    
    background_thread = threading.Thread(target=run_scan_worker)
    background_thread.daemon = True
    background_thread.start()
    
    return jsonify({
        "success": True,
        "message": "Reply scanner triggered in background."
    })

@app.route("/api/stop", methods=["POST"])
def api_stop():
    """
    Triggers a request to stop the campaign worker loop.
    """
    config.SHOULD_STOP = True
    append_log("[SYSTEM] Stop requested by user. Campaign will halt after current application step completes.")
    return jsonify({
        "success": True,
        "message": "Stop request sent to campaign worker."
    })

def map_headers(headers):
    mapping = {}
    for i, h in enumerate(headers):
        h_clean = str(h).strip().lower()
        if h_clean in ["company", "company name"]:
            mapping["company"] = i
        elif h_clean in ["role", "job role", "job title", "title", "position"]:
            mapping["role"] = i
        elif h_clean in ["hr email", "hr_email", "email", "hr / careers email", "careers email", "recruiter email", "hr/ careers email"]:
            mapping["hr_email"] = i
        elif h_clean in ["jd", "job description", "description"]:
            mapping["jd"] = i
            
    # Fallback partial matching
    for i, h in enumerate(headers):
        h_clean = str(h).strip().lower()
        if "company" in h_clean and "company" not in mapping:
            mapping["company"] = i
        if "role" in h_clean and "role" not in mapping:
            mapping["role"] = i
        if ("email" in h_clean or "hr" in h_clean or "careers" in h_clean) and "hr_email" not in mapping:
            mapping["hr_email"] = i
        if ("desc" in h_clean or "details" in h_clean or "jd" in h_clean) and "jd" not in mapping:
            mapping["jd"] = i
            
    return mapping

@app.route("/api/queue/import_sheet", methods=["POST"])
def api_queue_import_sheet():
    """
    Imports a list of jobs from a Google Sheet directly into jobs.csv queue.
    """
    data = request.json
    spreadsheet_id = data.get("spreadsheet_id", "").strip()
    if not spreadsheet_id:
        return jsonify({"success": False, "error": "Spreadsheet ID is required."}), 400
        
    try:
        services = get_services()
        sheets_service = services["sheets"]
        
        # Get first sheet name
        spreadsheet = sheets_service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        sheet_name = spreadsheet["sheets"][0]["properties"]["title"]
        
        # Read the sheet range
        result = sheets_service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=f"'{sheet_name}'!A1:Z500"
        ).execute()
        rows = result.get("values", [])
        
        if not rows:
            return jsonify({"success": False, "error": f"The sheet '{sheet_name}' is empty."}), 400
            
        headers = [str(h).strip() for h in rows[0]]
        mapping = map_headers(headers)
        
        # Check required columns
        required = ["company", "role", "hr_email"]
        missing = [r for r in required if r not in mapping]
        if missing:
            return jsonify({
                "success": False,
                "error": f"Could not find required columns: {', '.join(missing)}. Headers found: {', '.join(headers)}"
            }), 400
            
        # Load existing queue to check for duplicates
        csv_path = "jobs.csv"
        existing_queue = []
        if os.path.exists(csv_path):
            try:
                df = pd.read_csv(csv_path)
                df = df.fillna("")
                existing_queue = df.to_dict(orient="records")
            except:
                pass
        existing_keys = set(
            f"{str(j.get('company','')).strip().lower()}|{str(j.get('role','')).strip().lower()}"
            for j in existing_queue
        )
        
        # Load tracking logs to avoid importing already applied jobs
        applied_keys = set()
        try:
            logs = get_all_logs(sheets_service)
            for log_row in logs:
                c = str(log_row.get("Company", "")).strip().lower()
                r = str(log_row.get("Role", "")).strip().lower()
                if c and r:
                    applied_keys.add(f"{c}|{r}")
        except:
            pass
            
        added_count = 0
        new_jobs = []
        
        for row in rows[1:]:
            if not row or not any(row):
                continue
            padded_row = row + [""] * (len(headers) - len(row))
            
            company = str(padded_row[mapping["company"]]).strip()
            role = str(padded_row[mapping["role"]]).strip()
            hr_email = str(padded_row[mapping["hr_email"]]).strip()
            jd = str(padded_row[mapping["jd"]]).strip() if "jd" in mapping and mapping["jd"] < len(padded_row) else ""
            
            if not company or not role or not hr_email:
                continue
                
            key = f"{company.lower()}|{role.lower()}"
            if key not in existing_keys and key not in applied_keys:
                new_jobs.append([company, role, jd, hr_email])
                existing_keys.add(key)
                added_count += 1
                
        # Write/Append to CSV
        if new_jobs:
            with open(csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0:
                    writer.writerow(["company", "role", "jd", "hr_email"])
                writer.writerows(new_jobs)
                
        return jsonify({
            "success": True,
            "message": f"Successfully imported {added_count} new jobs into the queue.",
            "added_count": added_count
        })
    except Exception as e:
        return jsonify({"success": False, "error": f"Import failed: {e}"}), 500

@app.route("/api/tracker/reset", methods=["POST"])
def api_tracker_reset():
    """
    Resets the tracking spreadsheet log by clearing it and re-initializing the standard headers.
    """
    try:
        services = get_services()
        reset_sheet(services["sheets"])
        return jsonify({
            "success": True,
            "message": "Tracking sheet has been reset to default headers."
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/queue/move_unsent", methods=["POST"])
def api_queue_move_unsent():
    """
    Reads the tracking sheet, moves unsent/manually-pasted entries back to jobs.csv, 
    and updates the tracking sheet to keep only actual sent entries.
    """
    try:
        services = get_services()
        sheets_service = services["sheets"]
        
        # Read from tracking sheet
        result = sheets_service.spreadsheets().values().get(
            spreadsheetId=config.TRACKING_SHEET_ID,
            range="Sheet1!A1:Z1000"
        ).execute()
        rows = result.get("values", [])
        
        if not rows:
            return jsonify({"success": True, "message": "Tracking sheet is empty.", "added_count": 0})
            
        headers = [str(h).strip() for h in rows[0]]
        mapping = map_headers(headers)
        
        # Check if tracking sheet uses standard headers or user-pasted headers
        has_msg_id_col = False
        msg_id_idx = -1
        status_idx = -1
        
        for i, h in enumerate(headers):
            if h.lower() in ["gmail message id", "message id"]:
                msg_id_idx = i
                has_msg_id_col = True
            elif h.lower() == "status":
                status_idx = i
                
        sent_rows = []
        unsent_jobs = []
        
        # Parse data rows
        for row in rows[1:]:
            if not row or not any(row):
                continue
            padded_row = row + [""] * (len(headers) - len(row))
            
            is_sent = False
            if has_msg_id_col:
                msg_id = padded_row[msg_id_idx] if msg_id_idx < len(padded_row) else ""
                status = padded_row[status_idx] if status_idx < len(padded_row) else ""
                if msg_id or status.lower() == "sent":
                    is_sent = True
                    
            if is_sent:
                sent_rows.append(padded_row)
            else:
                # Extract job details using mapped columns
                company = padded_row[mapping["company"]] if "company" in mapping and mapping["company"] < len(padded_row) else ""
                role = padded_row[mapping["role"]] if "role" in mapping and mapping["role"] < len(padded_row) else ""
                hr_email = padded_row[mapping["hr_email"]] if "hr_email" in mapping and mapping["hr_email"] < len(padded_row) else ""
                jd = padded_row[mapping["jd"]] if "jd" in mapping and mapping["jd"] < len(padded_row) else ""
                
                if company or role or hr_email:
                    unsent_jobs.append({
                        "company": str(company).strip(),
                        "role": str(role).strip(),
                        "hr_email": str(hr_email).strip(),
                        "jd": str(jd).strip()
                    })
                    
        # Load existing queue to prevent duplicates
        csv_path = "jobs.csv"
        existing_queue = []
        if os.path.exists(csv_path):
            try:
                df = pd.read_csv(csv_path)
                df = df.fillna("")
                existing_queue = df.to_dict(orient="records")
            except:
                pass
        existing_keys = set(
            f"{str(j.get('company','')).strip().lower()}|{str(j.get('role','')).strip().lower()}"
            for j in existing_queue
        )
        
        added_count = 0
        new_jobs = []
        for job in unsent_jobs:
            key = f"{job['company'].lower()}|{job['role'].lower()}"
            if key not in existing_keys:
                new_jobs.append([job["company"], job["role"], job["jd"], job["hr_email"]])
                existing_keys.add(key)
                added_count += 1
                
        # Append to jobs.csv
        if new_jobs:
            with open(csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0:
                    writer.writerow(["company", "role", "jd", "hr_email"])
                writer.writerows(new_jobs)
                
        # Update tracking sheet (reverting headers to standard and writing only sent rows)
        from tracker import HEADERS as TRACKING_HEADERS
        sheets_service.spreadsheets().values().clear(
            spreadsheetId=config.TRACKING_SHEET_ID,
            range="Sheet1!A1:Z1000"
        ).execute()
        
        # Format sent rows back to standard headers layout
        formatted_sent = []
        if has_msg_id_col and len(headers) == len(TRACKING_HEADERS):
            formatted_sent = sent_rows
        else:
            # If the user pasted custom headers, none of them are "sent_rows" anyway.
            # But just in case, we map columns
            for row in sent_rows:
                # build a row of 8 elements matching TRACKING_HEADERS
                comp = row[mapping["company"]] if "company" in mapping and mapping["company"] < len(row) else ""
                rl = row[mapping["role"]] if "role" in mapping and mapping["role"] < len(row) else ""
                email = row[mapping["hr_email"]] if "hr_email" in mapping and mapping["hr_email"] < len(row) else ""
                # default the rest
                formatted_sent.append([comp, rl, email, "", "", "Sent", "No", ""])
                
        new_values = [TRACKING_HEADERS] + formatted_sent
        sheets_service.spreadsheets().values().update(
            spreadsheetId=config.TRACKING_SHEET_ID,
            range="Sheet1!A1",
            valueInputOption="USER_ENTERED",
            body={"values": new_values}
        ).execute()
        
        return jsonify({
            "success": True,
            "message": f"Moved {added_count} unsent/manually-pasted jobs to queue. Tracking sheet cleaned up.",
            "added_count": added_count
        })
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to move unsent entries: {e}"}), 500

@app.route("/api/settings", methods=["GET", "POST"])
def api_settings():
    """
    GET: Returns current configuration settings from config.py and .env.
    POST: Writes updated configuration settings to .env file and reloads config.py memory values.
    """
    env_path = ".env"
    
    if request.method == "GET":
        settings = {
            "BASE_RESUME_DOC_ID": config.BASE_RESUME_DOC_ID,
            "CUSTOMIZED_FOLDER_ID": config.CUSTOMIZED_FOLDER_ID,
            "TRACKING_SHEET_ID": config.TRACKING_SHEET_ID,
            "GEMINI_API_KEY": config.GEMINI_API_KEY,
            "GEMINI_MODEL": config.GEMINI_MODEL,
            "DAILY_LIMIT": config.DAILY_LIMIT,
            "DELAY_BETWEEN_EMAILS": config.DELAY_BETWEEN_EMAILS,
            "KEEP_DOC_COPY": config.KEEP_DOC_COPY,
            "YOUR_NAME": config.YOUR_NAME,
            "YOUR_PHONE": config.YOUR_PHONE,
            "YOUR_LINKEDIN": config.YOUR_LINKEDIN,
            "YOUR_COLLEGE": config.YOUR_COLLEGE
        }
        return jsonify({
            "success": True,
            "settings": settings
        })

    elif request.method == "POST":
        data = request.json
        try:
            # Write to .env file
            with open(env_path, "w", encoding="utf-8") as f:
                for key, val in data.items():
                    # Sanitize val
                    val_str = str(val).replace('"', '\\"').replace('\n', '')
                    f.write(f'{key}="{val_str}"\n')
            
            # Hot reload in-memory config values
            config.BASE_RESUME_DOC_ID = data.get("BASE_RESUME_DOC_ID", config.BASE_RESUME_DOC_ID)
            config.CUSTOMIZED_FOLDER_ID = data.get("CUSTOMIZED_FOLDER_ID", config.CUSTOMIZED_FOLDER_ID)
            config.TRACKING_SHEET_ID = data.get("TRACKING_SHEET_ID", config.TRACKING_SHEET_ID)
            config.GEMINI_API_KEY = data.get("GEMINI_API_KEY", config.GEMINI_API_KEY)
            config.GEMINI_MODEL = data.get("GEMINI_MODEL", config.GEMINI_MODEL)
            config.DAILY_LIMIT = int(data.get("DAILY_LIMIT", config.DAILY_LIMIT))
            config.DELAY_BETWEEN_EMAILS = int(data.get("DELAY_BETWEEN_EMAILS", config.DELAY_BETWEEN_EMAILS))
            
            keep_doc = data.get("KEEP_DOC_COPY", config.KEEP_DOC_COPY)
            config.KEEP_DOC_COPY = keep_doc if isinstance(keep_doc, bool) else str(keep_doc).lower() in ("true", "1", "yes")
            
            config.YOUR_NAME = data.get("YOUR_NAME", config.YOUR_NAME)
            config.YOUR_PHONE = data.get("YOUR_PHONE", config.YOUR_PHONE)
            config.YOUR_LINKEDIN = data.get("YOUR_LINKEDIN", config.YOUR_LINKEDIN)
            config.YOUR_COLLEGE = data.get("YOUR_COLLEGE", config.YOUR_COLLEGE)
            
            # Expose API key in system env (so customizer can pick it up)
            os.environ["GEMINI_API_KEY"] = config.GEMINI_API_KEY
            
            return jsonify({
                "success": True,
                "message": "Settings updated successfully."
            })
        except Exception as e:
            return jsonify({
                "success": False,
                "error": f"Failed to save settings: {e}"
            }), 500

if __name__ == "__main__":
    # Create templates directory if it doesn't exist
    os.makedirs("templates", exist_ok=True)
    print("Starting local Flask server on http://127.0.0.1:5000...")
    app.run(host="127.0.0.1", port=5000, debug=True)
