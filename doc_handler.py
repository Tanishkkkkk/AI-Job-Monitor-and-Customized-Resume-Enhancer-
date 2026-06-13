import io
from googleapiclient.http import MediaIoBaseDownload
import config

def find_heading_index(doc, heading_text):
    """
    Searches the document structural elements for the specified heading text
    and returns its start index. Returns 1 if not found.
    """
    for element in doc.get("body", {}).get("content", []):
        if "paragraph" in element:
            text = ""
            for run in element["paragraph"].get("elements", []):
                text += run.get("textRun", {}).get("content", "")
            if heading_text.lower() in text.lower():
                return element.get("startIndex")
    return 1  # Default to top of the document

def create_customized_pdf(docs_service, drive_service, job, edits):
    """
    Copies the base resume Google Doc, applies AI's modifications,
    exports it to PDF, and optionally deletes the Doc copy.
    Returns the raw PDF bytes.
    """
    if not config.BASE_RESUME_DOC_ID or config.BASE_RESUME_DOC_ID == "YOUR_GOOGLE_DOC_ID_HERE":
        raise ValueError("BASE_RESUME_DOC_ID is not configured in config.py or .env")
        
    print(f"Duplicating base resume Google Doc (ID: {config.BASE_RESUME_DOC_ID})...")
    
    # 1. Copy the base resume Doc
    copy_body = {
        "name": f"Resume_{job['company']}_{job['role'].replace(' ', '_')}"
    }
    
    # Add parent folder if specified
    if config.CUSTOMIZED_FOLDER_ID and config.CUSTOMIZED_FOLDER_ID != "YOUR_DRIVE_FOLDER_ID_HERE":
        copy_body["parents"] = [config.CUSTOMIZED_FOLDER_ID]
        
    copy_meta = drive_service.files().copy(
        fileId=config.BASE_RESUME_DOC_ID,
        body=copy_body
    ).execute()
    
    doc_id = copy_meta["id"]
    print(f"Created customized Google Doc copy (ID: {doc_id})")

    try:
        # Get the copied document details to find heading index
        doc_data = docs_service.documents().get(documentId=doc_id).execute()
        
        # 2. Build update requests
        requests = []
        
        # Find where to insert the summary (above Education or top of page)
        target_index = find_heading_index(doc_data, "EDUCATION")
        if target_index == 1:
            # Fallback to search for "Education" (case variation)
            target_index = find_heading_index(doc_data, "Education")
            
        print(f"Target index for Professional Summary: {target_index}")
        
        # Insert summary
        summary_header = "PROFESSIONAL SUMMARY\n"
        summary_body = f"{edits['summary']}\n"
        summary_text = summary_header + summary_body
        
        requests.append({
            "insertText": {
                "location": {"index": target_index},
                "text": summary_text
            }
        })
        
        # Style the inserted Professional Summary Header
        requests.append({
            "updateTextStyle": {
                "range": {
                    "startIndex": target_index,
                    "endIndex": target_index + len(summary_header) - 1  # Exclude \n
                },
                "textStyle": {
                    "bold": True,
                    "foregroundColor": {
                        "color": {
                            "rgbColor": {
                                "red": 0.101960786,
                                "green": 0.32156864,
                                "blue": 0.4627451
                            }
                        }
                    },
                    "fontSize": {
                        "magnitude": 10.5,
                        "unit": "PT"
                    },
                    "weightedFontFamily": {
                        "fontFamily": "Arial",
                        "weight": 700
                    }
                },
                "fields": "bold,foregroundColor,fontSize,weightedFontFamily"
            }
        })
        
        requests.append({
            "updateParagraphStyle": {
                "range": {
                    "startIndex": target_index,
                    "endIndex": target_index + len(summary_header)
                },
                "paragraphStyle": {
                    "spaceAbove": {
                        "magnitude": 10,
                        "unit": "PT"
                    },
                    "spaceBelow": {
                        "magnitude": 4,
                        "unit": "PT"
                    },
                    "borderBottom": {
                        "color": {
                            "color": {
                                "rgbColor": {
                                    "red": 0.101960786,
                                    "green": 0.32156864,
                                    "blue": 0.4627451
                                }
                            }
                        },
                        "width": {
                            "magnitude": 0.75,
                            "unit": "PT"
                        },
                        "padding": {
                            "magnitude": 1,
                            "unit": "PT"
                        },
                        "dashStyle": "SOLID"
                    }
                },
                "fields": "spaceAbove,spaceBelow,borderBottom"
            }
        })
        
        # Style the inserted Professional Summary Body Content
        requests.append({
            "updateTextStyle": {
                "range": {
                    "startIndex": target_index + len(summary_header),
                    "endIndex": target_index + len(summary_text) - 1  # Exclude \n
                },
                "textStyle": {
                    "bold": False,
                    "foregroundColor": {
                        "color": {
                            "rgbColor": {
                                "red": 0.0,
                                "green": 0.0,
                                "blue": 0.0
                            }
                        }
                    },
                    "fontSize": {
                        "magnitude": 9,
                        "unit": "PT"
                    },
                    "weightedFontFamily": {
                        "fontFamily": "Arial",
                        "weight": 400
                    }
                },
                "fields": "bold,foregroundColor,fontSize,weightedFontFamily"
            }
        })
        
        requests.append({
            "updateParagraphStyle": {
                "range": {
                    "startIndex": target_index + len(summary_header),
                    "endIndex": target_index + len(summary_text)
                },
                "paragraphStyle": {
                    "spaceAbove": {
                        "magnitude": 2,
                        "unit": "PT"
                    },
                    "spaceBelow": {
                        "magnitude": 6,
                        "unit": "PT"
                    },
                    "lineSpacing": 100.0,
                    "indentFirstLine": {
                        "magnitude": 0,
                        "unit": "PT"
                    },
                    "indentStart": {
                        "magnitude": 0,
                        "unit": "PT"
                    },
                    "borderBottom": None
                },
                "fields": "spaceAbove,spaceBelow,lineSpacing,indentFirstLine,indentStart,borderBottom"
            }
        })
        
        # Replace project/experience snippets
        project_edits = edits.get("project_edits", [])
        print(f"Queueing {len(project_edits)} project text modifications...")
        for edit in project_edits:
            original = edit.get("original")
            replacement = edit.get("replacement")
            if original and replacement:
                requests.append({
                    "replaceAllText": {
                        "containsText": {
                            "text": original,
                            "matchCase": True  # match exactly
                        },
                        "replaceText": replacement
                    }
                })
                
        # Append new skills to skills section
        new_skills = edits.get("new_skills", [])
        if new_skills:
            skills_str = ", ".join(new_skills)
            print(f"Adding new skills to resume: {skills_str}")
            # Target "Data / AI: " and "Data/AI: " lines to blend them in
            for target_text in ["Data / AI: ", "Data/AI: "]:
                requests.append({
                    "replaceAllText": {
                        "containsText": {
                            "text": target_text,
                            "matchCase": True
                        },
                        "replaceText": f"{target_text}{skills_str}, "
                    }
                })
            
        # Execute batch updates on the document
        if requests:
            print("Applying updates to the Google Doc...")
            docs_service.documents().batchUpdate(
                documentId=doc_id,
                body={"requests": requests}
            ).execute()
            
        # 3. Export Doc as PDF bytes
        print("Exporting customized resume to PDF...")
        pdf_bytes = drive_service.files().export(
            fileId=doc_id,
            mimeType="application/pdf"
        ).execute()
        
        # 4. Clean up Google Doc copy if requested
        if not config.KEEP_DOC_COPY:
            print("Deleting temporary Google Doc copy (KEEP_DOC_COPY is False)...")
            drive_service.files().delete(fileId=doc_id).execute()
            
        print("Resume customization and PDF export complete.")
        return pdf_bytes
        
    except Exception as e:
        # Try to clean up the copy on failure
        try:
            print("Error occurred, attempting to clean up Google Doc copy...")
            drive_service.files().delete(fileId=doc_id).execute()
        except:
            pass
        raise Exception(f"Failed to customize resume Google Doc: {e}")
