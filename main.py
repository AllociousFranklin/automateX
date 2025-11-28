from fastapi import FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import json
import re

# NEW: dynamic client generator
from gemini_client import get_client, MODEL_NAME

# ============================================
# FASTAPI + CORS
# ============================================
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600
)


@app.options("/autofill")
async def options_autofill():
    return {"status": "ok"}


# ============================================
# MODELS
# ============================================
class FormItem(BaseModel):
    id: int
    question: str
    type: str
    options: Optional[List[str]] = None
    rows: Optional[List[str]] = None


class FormRequest(BaseModel):
    items: List[FormItem]


# ============================================
# MAIN LOGIC
# ============================================
@app.post("/autofill")
async def autofill_form(
    data: FormRequest,
    request: Request,
    x_api_key: str = Header(None)
):
    # ===================================================
    # EXTRACT USER API KEY FROM HEADER
    # ===================================================
    if not x_api_key:
        return {"status": "error", "reason": "missing_api_key", "answers": []}

    client = get_client(x_api_key)

    # ===================================================
    # BUILD PROMPT
    # ===================================================
    prompt_blocks = ""

    for item in data.items:

        if item.type == "grid":
            prompt_blocks += f"""
GRID QUESTION (id={item.id})
Question: {item.question}

ROWS:
{item.rows}

COLUMNS:
{item.options}

RULES:
- Output one JSON object per row.
- Must equal number of rows.
- Exact format:
{{ "id": {item.id}, "row": "ROW", "answer": "COLUMN" }}
"""

        elif item.type == "mcq":
            prompt_blocks += f"""
MCQ QUESTION (id={item.id})
Question: {item.question}

OPTIONS:
{item.options}

RULE:
Choose exactly ONE.

FORMAT:
{{ "id": {item.id}, "answer": "OPTION" }}
"""

        else:
            prompt_blocks += f"""
TEXT QUESTION (id={item.id})
Question: {item.question}

FORMAT:
{{ "id": {item.id}, "answer": "short answer" }}
"""

    final_prompt = f"""
You are AutoPilotX AI.

STRICT RULES:
- Output ONLY JSON ARRAY.
- NO markdown.
- NO explanation.

FORMAT:
[
  {{ "id": 0, "answer": "xxx" }},
  {{ "id": 1, "row": "xxx", "answer": "xxx" }}
]

NOW ANSWER:

{prompt_blocks}
"""

    # ===================================================
    # CALL GEMINI
    # ===================================================
    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=final_prompt
        )
        raw = response.text.strip()

        print("\n======== RAW GENAI OUTPUT ========")
        print(raw)
        print("===================================\n")

    except Exception as e:
        print("API ERROR:", e)
        return {"status": "error", "reason": "api_error", "answers": []}

    # ===================================================
    # JSON PARSING
    # ===================================================
    answers = None
    try:
        answers = json.loads(raw)
    except:
        answers = None

    if answers is None:
        match = re.search(r"\[[\s\S]*\]", raw)
        if match:
            try:
                answers = json.loads(match.group(0))
            except:
                answers = []

    if not answers:
        answers = []

    # ===================================================
    # GRID FIX (auto-fill missing rows)
    # ===================================================
    clean_answers = []

    for item in data.items:
        if item.type == "grid":
            found = [a for a in answers if a.get("id") == item.id]

            if len(found) != len(item.rows):
                print("⚠ GRID FIX APPLIED")
                for r in item.rows:
                    clean_answers.append({
                        "id": item.id,
                        "row": r,
                        "answer": item.options[0]
                    })
                continue

            clean_answers.extend(found)

        else:
            found = [a for a in answers if a.get("id") == item.id]
            if found:
                clean_answers.append(found[0])
            else:
                clean_answers.append({
                    "id": item.id,
                    "answer": item.options[0] if item.options else ""
                })

    return {"status": "success", "answers": clean_answers}
