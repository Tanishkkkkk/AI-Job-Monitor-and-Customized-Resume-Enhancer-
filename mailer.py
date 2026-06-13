import base64
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import config

def send_application(gmail_service, job, cover_letter_body, pdf_bytes):
    """
    Constructs a MIME email with the cover letter body, attaches the customized resume PDF,
    and sends it via the Gmail API.
    Returns the Gmail message ID on success.
    """
    print(f"Preparing email application to {job['hr_email']} for {job['role']} at {job['company']}...")
    
    # 1. Create Multipart message container
    msg = MIMEMultipart()
    msg["to"] = job["hr_email"]
    msg["subject"] = f"Internship Application – {job['role']} | {config.YOUR_COLLEGE} | AI & Robotics"

    # 2. Add email text body
    email_body = f"""Dear Hiring Team,

{cover_letter_body}

Best regards,
{config.YOUR_NAME}
B.Tech Artificial Intelligence & Robotics (3rd Year) | {config.YOUR_COLLEGE}
{config.YOUR_PHONE} | {config.YOUR_LINKEDIN}
"""
    msg.attach(MIMEText(email_body, "plain"))

    # 3. Attach customized PDF resume
    filename = f"Resume_{config.YOUR_NAME.replace(' ', '_')}_{job['company'].replace(' ', '_')}.pdf"
    
    part = MIMEBase("application", "octet-stream")
    part.set_payload(pdf_bytes)
    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition",
        f"attachment; filename={filename}"
    )
    msg.attach(part)

    # 4. Base64url encode the message
    raw_message = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    
    # 5. Send message using Gmail API
    print("Sending email via Gmail API...")
    try:
        sent_msg = gmail_service.users().messages().send(
            userId="me",
            body={"raw": raw_message}
        ).execute()
        
        msg_id = sent_msg["id"]
        print(f"Email sent successfully. Gmail Message ID: {msg_id}")
        return msg_id
    except Exception as e:
        raise Exception(f"Failed to send email via Gmail API: {e}")
