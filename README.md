# 🤖 AI Job Application & Resume Enhancer

> **An intelligent, fully automated job application system** that uses Google Gemini AI to customize your resume, write personalized cover letters, and send applications — all managed from a sleek web dashboard.

---

## 🚀 What This Project Does

This tool automates the entire job application process from end to end:

1. **Reads your base resume** from a Google Doc
2. **Uses Gemini AI** to tailor your resume and write a unique cover letter for each job
3. **Creates a customized PDF** of the resume via Google Docs API
4. **Sends the email** with the PDF attached via Gmail API
5. **Tracks every application** in a Google Sheet
6. **Monitors recruiter replies** automatically and updates the tracking sheet
7. **All controlled from a beautiful web dashboard** built with Flask + Vanilla HTML/CSS/JS

---

## 📖 How We Built This — From Scratch to Here

### 🗓️ Phase 1: The Core Idea & Problem Statement
We started by asking: *"What if applying to 50 companies took the same effort as applying to 1?"*

The problem was clear — manually customizing a resume and writing a cover letter for each company is slow, repetitive, and draining. The solution: automate it with AI.

### 🔧 Phase 2: Setting Up Google API Authentication (`auth.py`)
The first real challenge was getting Python to talk to Google services. We used **Google OAuth 2.0** to authenticate with four Google APIs at once:
- Google Docs (to read and edit resumes)
- Google Drive (to copy and export documents)
- Gmail (to send emails)
- Google Sheets (to track applications)

We built a smart token-caching system (`token.pickle`) so you only authenticate once — the app refreshes the token automatically after that.

### 🧠 Phase 3: AI-Powered Resume Customization (`customizer.py`)
This is the heart of the project. We crafted a very specific prompt for **Google Gemini** that asks the AI to:
- Generate a 3-sentence professional summary tailored to each role
- Identify exact phrases in your resume to rewrite with job-specific keywords
- Suggest new skills mentioned in the Job Description not already on your resume
- Write a 3-paragraph cover letter email body

The output is a strict JSON object that the rest of the pipeline consumes. We added retry logic with exponential backoff to handle Gemini API rate limits (429 errors) gracefully.

### 📄 Phase 4: Dynamic PDF Generation (`doc_handler.py`)
Instead of building a PDF renderer from scratch, we used a clever trick:
1. **Copy** the base Google Doc resume for each company
2. **Apply AI's edits** using Google Docs' `batchUpdate` API (insert text, replace text, apply styles)
3. **Export** the styled document directly as a PDF via Google Drive API
4. Optionally **delete** the temporary Doc copy to keep Drive clean

This approach preserves all your original resume formatting and fonts while injecting new content.

### 📧 Phase 5: Automated Emailing (`mailer.py`)
We used Python's standard `email` library to construct a proper MIME email:
- Professional subject line with your college name and role
- Cover letter body from Gemini
- Customized PDF resume attached
- Sent via Gmail API using Base64url encoding

### 📊 Phase 6: Application Tracking (`tracker.py`)
Every sent application is logged into a Google Sheet with:
- Company & Role
- HR Email
- Timestamp of sending
- Gmail Message ID
- Status (Sent / Replied)
- Reply snippet (if any)

### 📬 Phase 7: Reply Detection (`reply_checker.py`)
We built a reply scanner that:
1. Reads all logged Message IDs from the Google Sheet
2. Fetches the Gmail thread for each application
3. Checks if the HR's email address appears in any subsequent message in the thread
4. If yes, updates the Google Sheet with `Reply Received: Yes` and the reply snippet

### ⚙️ Phase 8: The Orchestrator (`main.py`)
`run_campaign()` is the master function that chains everything together in the right order — auth → init sheet → read queue → fetch resume → loop over jobs → customize → generate PDF → send email → log → delay → repeat. It also has a daily limit and graceful stop capability.

### 🌐 Phase 9: The Web Dashboard (`app.py` + `templates/index.html`)
The final and most polished phase was wrapping everything in a **Flask web app** with a full REST API:
- **Live real-time logs** streamed to the browser
- **Job queue management** — add, delete, import from Google Sheets
- **Campaign controls** — Start, Stop, Scan Replies
- **Settings panel** — update all configuration without touching code
- **Application tracker dashboard** — see all sent applications in a table

The UI is a single-page app (`index.html` ~82KB) with custom CSS animations, dark glassmorphism design, and polling-based live log updates.

---

## 🛠️ Tech Stack

### Backend
| Technology | Purpose |
|---|---|
| **Python 3.10+** | Core programming language |
| **Flask** | Web framework for the dashboard & REST API |
| **Pandas** | CSV job queue management |
| **Threading** | Background execution of campaigns (non-blocking UI) |

### Google APIs (via `google-api-python-client`)
| API | Purpose |
|---|---|
| **Google Docs API v1** | Read base resume content; apply text edits & styles |
| **Google Drive API v3** | Copy resume docs; export to PDF; delete temp copies |
| **Gmail API v1** | Compose and send emails with PDF attachments |
| **Google Sheets API v4** | Log applications; track replies; import job lists |

### AI / Intelligence
| Technology | Purpose |
|---|---|
| **Google Gemini API** (`gemini-2.5-flash`) | Resume customization, cover letter writing |
| **REST requests** | Direct HTTP calls to Gemini's `generateContent` endpoint |

### Authentication
| Technology | Purpose |
|---|---|
| **Google OAuth 2.0** | Secure authorization for all Google API services |
| **`google-auth-oauthlib`** | OAuth flow + token management |
| **`token.pickle`** | Local credential caching (auto-refresh) |

### Frontend
| Technology | Purpose |
|---|---|
| **Vanilla HTML5 / CSS3** | Dashboard structure and styling |
| **Vanilla JavaScript** | API calls, live log polling, dynamic UI updates |
| **Glassmorphism CSS Design** | Modern, premium dark UI aesthetic |

### Dev & Config
| Technology | Purpose |
|---|---|
| **`.env` file** | Secret keys and configuration |
| **`jobs.csv`** | Local job application queue |
| **`credentials.json`** | Google OAuth client secrets |

---

## 📁 Project Structure

```
Ai-Job Application and Resume Enhancer/
│
├── app.py              # Flask web server & all REST API endpoints
├── main.py             # Core orchestrator — runs the full campaign loop
├── auth.py             # Google OAuth 2.0 authentication & service builder
├── customizer.py       # Gemini AI integration — resume & cover letter generation
├── doc_handler.py      # Google Docs PDF generation pipeline
├── mailer.py           # Gmail email construction & sending
├── tracker.py          # Google Sheets application logging & tracking
├── reply_checker.py    # Gmail thread scanner for recruiter replies
├── config.py           # Central config loader from .env
│
├── templates/
│   └── index.html      # Full web dashboard (single-page app)
│
├── jobs.csv            # Job application queue (company, role, JD, HR email)
├── credentials.json    # Google OAuth client secrets (DO NOT commit to git)
├── token.pickle        # Cached OAuth token (auto-generated, DO NOT commit)
├── .env                # Environment variables & API keys (DO NOT commit)
└── .gitignore          # Excludes secrets from version control
```

---

## 🎓 What You Should Learn to Build This Project

Here's a structured learning path — from absolute basics to everything used in this project.

### 🟢 Level 1 — Python Fundamentals
These are non-negotiable before starting:
- **Variables, data types, loops, conditionals** — the absolute basics
- **Functions** — defining, calling, passing arguments, return values
- **Lists, Dictionaries** — Python's core data structures
- **File I/O** — reading and writing `.txt`, `.csv`, `.json` files
- **Exception Handling** — `try / except / finally` blocks
- **Modules & Imports** — using the standard library and third-party packages
- **`os` module** — file path checking, environment variables
- **String formatting** — f-strings, `.strip()`, `.lower()`, etc.

> 📘 Resource: [Python.org Official Tutorial](https://docs.python.org/3/tutorial/)

---

### 🟡 Level 2 — Core Libraries & Concepts Used Here

#### Working with Data
- **`json`** — parsing and dumping JSON responses (used to parse Gemini's output)
- **`csv`** — reading and writing CSV files (jobs queue)
- **`pandas`** — DataFrame operations, CSV management, filtering rows

#### Networking & HTTP
- **`requests`** library — making HTTP POST requests to Gemini API
- Understanding **HTTP status codes** — especially 200, 400, 429, 500
- Understanding **REST APIs** — endpoints, JSON payloads, headers

#### Email Handling
- **`email.mime`** — constructing MIME email messages with text and attachments
- **`base64`** — encoding email messages for Gmail API

#### Concurrency
- **`threading`** — running background tasks without blocking the web server

---

### 🔵 Level 3 — Web Development (Flask)
- **Flask basics** — creating a Flask app, defining routes with `@app.route()`
- **HTTP Methods** — `GET` vs `POST` requests
- **`request` object** — reading JSON body from incoming requests (`request.json`)
- **`jsonify`**  — returning JSON responses from Flask endpoints
- **`render_template`** — serving HTML files from the `templates/` folder
- **REST API design** — how to structure API endpoints logically

> 📘 Resource: [Flask Official Quickstart](https://flask.palletsprojects.com/en/latest/quickstart/)

---

### 🟣 Level 4 — Google APIs (The Big Ones)

#### Step 1: Google Cloud Console
- Creating a Google Cloud Project
- Enabling APIs (Docs, Drive, Gmail, Sheets)
- Creating OAuth 2.0 credentials and downloading `credentials.json`
- Understanding OAuth **Scopes** — what permissions you are requesting

#### Step 2: Google Auth Library
- **`google-auth-oauthlib`** — running the OAuth 2.0 local server flow
- Understanding access tokens, refresh tokens, and token expiry
- Caching credentials with `pickle`

#### Step 3: Google API Client
- **`googleapiclient.discovery.build()`** — building service clients
- **Google Docs API** — reading document body content, `batchUpdate`, `insertText`, `replaceAllText`, `updateTextStyle`
- **Google Drive API** — `files().copy()`, `files().export()`, `files().delete()`
- **Gmail API** — `users().messages().send()`, `users().messages().get()`, `users().threads().get()`
- **Google Sheets API** — `spreadsheets().values().get()`, `append()`, `update()`, `clear()`

> 📘 Resource: [Google API Python Client Docs](https://googleapis.github.io/google-api-python-client/docs/)

---

### 🔴 Level 5 — AI / Gemini API
- Understanding **Large Language Models (LLMs)** — what they are, what they can and can't do
- **Prompt Engineering** — writing clear, specific prompts with output format constraints
- Calling **Google Gemini's REST API** directly via `requests.post()`
- Handling **JSON output** from LLM responses — stripping markdown fences, parsing JSON
- **Rate limiting** — understanding HTTP 429 errors and implementing retry with exponential backoff

> 📘 Resource: [Google AI Studio / Gemini API Docs](https://ai.google.dev/api/rest)

---

### ⚫ Level 6 — Frontend (Dashboard)
- **HTML5** — semantic structure, forms, tables
- **CSS3** — flexbox, grid, transitions, animations, glassmorphism (`backdrop-filter`, `rgba`)
- **Vanilla JavaScript**:
  - `fetch()` API — making HTTP requests to your Flask backend
  - `setInterval()` — polling backend for live log updates
  - DOM manipulation — `getElementById`, `innerHTML`, `classList`
  - Async/await patterns for cleaner API calls

---

### ⚙️ Bonus — Good Engineering Practices
- **`.env` files** — keeping secrets out of your source code
- **`.gitignore`** — never committing `credentials.json`, `token.pickle`, `.env` to Git
- **Config modules** — centralizing all configuration in one file (`config.py`)
- **Graceful error handling** — never letting one failed application crash the entire campaign
- **Logging** — timestamped logs for debugging and monitoring

---

## ⚡ Quick Setup Guide

### Prerequisites
- Python 3.10+
- A Google account with access to Google Cloud Console
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/)

### 1. Install Dependencies
```bash
pip install flask pandas google-api-python-client google-auth-oauthlib requests
```

### 2. Google Cloud Setup
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project
3. Enable: **Google Docs API**, **Google Drive API**, **Gmail API**, **Google Sheets API**
4. Go to **Credentials** → Create **OAuth 2.0 Client ID** (Desktop App)
5. Download the JSON and rename it to `credentials.json`, place in project root

### 3. Configure `.env`
Create a `.env` file in the project root:
```env
BASE_RESUME_DOC_ID="your_google_doc_id"
CUSTOMIZED_FOLDER_ID="your_drive_folder_id"
TRACKING_SHEET_ID="your_google_sheet_id"
GEMINI_API_KEY="your_gemini_api_key"
GEMINI_MODEL="gemini-2.5-flash"
DAILY_LIMIT="50"
DELAY_BETWEEN_EMAILS="30"
KEEP_DOC_COPY="False"
YOUR_NAME="Your Full Name"
YOUR_PHONE="+91-XXXXXXXXXX"
YOUR_LINKEDIN="linkedin.com/in/yourprofile"
YOUR_COLLEGE="Your College Name"
```

### 4. Run the Dashboard
```bash
python app.py
```
Open your browser at **http://127.0.0.1:5000**

On first run, a browser window will open for Google OAuth authentication. After that, the token is cached and you won't need to authenticate again.

---

## 🔒 Security Notes

> **Never commit these files to Git:**
> - `credentials.json` — your Google OAuth client secrets
> - `token.pickle` — your cached access token
> - `.env` — your API keys

All three are already listed in `.gitignore`.

---

## 🤝 Contributing
Feel free to fork and enhance this project! Ideas for future improvements:
- [ ] LinkedIn Easy Apply automation
- [ ] Support for multiple base resumes (different roles/domains)
- [ ] Email scheduling with delays across days
- [ ] Analytics dashboard with charts for application success rates
- [ ] Webhook support for real-time reply notifications

---

*Built with ❤️ by a 3rd-year B.Tech AI & Robotics student who got tired of copy-pasting resumes.*
