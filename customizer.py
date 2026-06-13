import json
import re
import requests
import config

def get_resume_text(docs_service, doc_id):
    """
    Retrieves the plain text of a Google Doc using the Docs API.
    """
    try:
        doc = docs_service.documents().get(documentId=doc_id).execute()
        text = ""
        for block in doc.get("body", {}).get("content", []):
            for element in block.get("paragraph", {}).get("elements", []):
                text += element.get("textRun", {}).get("content", "")
        return text
    except Exception as e:
        raise Exception(f"Failed to read resume from Google Docs (ID: {doc_id}): {e}")

def customize_resume(resume_text, job):
    """
    Uses the Google Gemini API to analyze the resume and the job description,
    returning a customized summary, project edits, new skills, and cover letter.
    """
    if not config.GEMINI_API_KEY or config.GEMINI_API_KEY == "YOUR_GEMINI_API_KEY_HERE":
        raise ValueError("Gemini API key is not configured. Please set GEMINI_API_KEY in your config or .env file.")

    prompt = f"""
You are an expert resume writer. Given this candidate's resume and a target job description, return ONLY a valid JSON object with these exact keys:

{{
  "summary": "A 3-sentence professional summary tailored to this role. Mention the candidate's B.Tech in Artificial Intelligence & Robotics background, key matching skills, and alignment with the target company's mission.",
  "project_edits": [
    {{"original": "exact sentence or phrase from the original resume", "replacement": "revised sentence or phrase containing relevant keywords from the JD (integrated naturally without exaggerating or lying)"}}
  ],
  "new_skills": ["missing_skill1", "missing_skill2"],
  "cover_letter_body": "A short, compelling 3-paragraph cover letter email body. Paragraph 1: brief introduction as a 3rd year B.Tech student in AI & Robotics at {config.YOUR_COLLEGE} seeking an internship. Paragraph 2: explain why you are excited about this specific role at {job['company']} and connect it with your project experience. Paragraph 3: CTA requesting an interview. Do NOT include any email subject line, salutation ('Dear Hiring Team'), or closing sign-off ('Best regards') — just the body paragraphs."
}}

Constraints:
1. 'project_edits' list must contain between 1 and 4 entries.
2. The 'original' string in 'project_edits' MUST be an EXACT character-for-character substring of the original resume text provided below, so that it can be found and replaced. If you change even one comma or space, the replace function will fail.
3. The 'new_skills' list should only include skills mentioned in the JD that are not already listed in the resume. Keep this list compact (max 5 skills).
4. The professional summary should be concise (around 50-60 words).
5. The cover letter should sound like an enthusiastic, capable, and confident 3rd-year engineering student.

Job Details:
Role: {job['role']}
Company: {job['company']}
Job Description:
{job['jd']}

Candidate's Original Resume:
{resume_text}

Return ONLY the raw JSON block. Do NOT include any markdown formatting (like ```json), introduction, or follow-up explanations.
"""
    
    import time
    print(f"Sending customization request to Gemini ({config.GEMINI_MODEL})...")
    url = f"https://generativelanguage.googleapis.com/v1/models/{config.GEMINI_MODEL}:generateContent?key={config.GEMINI_API_KEY}"
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }]
    }
    
    max_retries = 3
    retry_delay = 5
    
    for attempt in range(max_retries + 1):
        try:
            response = requests.post(url, headers=headers, json=payload)
            if response.status_code == 429:
                if attempt < max_retries:
                    print(f"[RATE LIMIT] Gemini API returned 429. Retrying in {retry_delay}s... (Attempt {attempt + 1}/{max_retries})")
                    time.sleep(retry_delay)
                    retry_delay *= 2
                    continue
                else:
                    print("[RATE LIMIT] Gemini API rate limit retries exhausted.")
            
            response.raise_for_status()
            res_json = response.json()
            raw_content = res_json["candidates"][0]["content"]["parts"][0]["text"].strip()
            
            # Strip markdown block delimiters if present
            if "```" in raw_content:
                match = re.search(r'```(?:json)?\s*(.*?)\s*```', raw_content, re.DOTALL)
                if match:
                    raw_content = match.group(1).strip()
                else:
                    raw_content = raw_content.replace("```json", "").replace("```", "").strip()
            
            # Parse output JSON
            custom_data = json.loads(raw_content)
            return custom_data
        except requests.exceptions.HTTPError as e:
            if response.status_code == 429 and attempt < max_retries:
                print(f"[RATE LIMIT] Gemini API HttpError 429. Retrying in {retry_delay}s... (Attempt {attempt + 1}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay *= 2
                continue
            
            # Check if error response details can be printed
            try:
                err_details = response.json()
                print(f"Gemini API HttpError Details: {json.dumps(err_details, indent=2)}")
            except:
                pass
            raise Exception(f"Google Gemini API Request Failed: {e}")
        except json.JSONDecodeError as e:
            print(f"Error decoding JSON from Gemini response: {e}")
            print("Raw response content was:")
            print(raw_content)
            raise Exception("Gemini did not return a valid JSON response. Please try again.")
