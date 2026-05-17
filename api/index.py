from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, JSONResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import json
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from typing import List, Optional
import requests
import time
import re
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import smtplib

# Load environment variables from .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv not installed, use system env vars

app = FastAPI()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== ENVIRONMENT & OAUTH ====================
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:3000/auth/google/callback")

VERCEL_URL = os.getenv("VERCEL_URL", "")
if VERCEL_URL and not VERCEL_URL.startswith("http"):
    VERCEL_URL = f"https://{VERCEL_URL}"

if VERCEL_URL:
    GOOGLE_REDIRECT_URI = f"{VERCEL_URL}/auth/google/callback"

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_DIAGNOSIS_MODEL = os.getenv("OLLAMA_DIAGNOSIS_MODEL", OLLAMA_MODEL)
OLLAMA_REPORT_MODEL = os.getenv("OLLAMA_REPORT_MODEL", OLLAMA_MODEL)
OLLAMA_RESEARCH_MODEL = os.getenv("OLLAMA_RESEARCH_MODEL", OLLAMA_MODEL)
RESEARCH_MAX_SOURCES = int(os.getenv("RESEARCH_MAX_SOURCES", "6"))
RESEARCH_TIMEOUT_SECONDS = int(os.getenv("RESEARCH_TIMEOUT_SECONDS", "20"))
RESEARCH_WEB_ENABLED = os.getenv("RESEARCH_WEB_ENABLED", "true").lower() == "true"
EMAIL_USER = os.getenv("EMAIL_USER", "")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.getenv("VERCEL_URL"):
    DATA_DIR = os.getenv("DATA_DIR", "/tmp/agritech-data")
else:
    DATA_DIR = os.getenv("DATA_DIR", os.path.join(BASE_DIR, "data"))
MEMORY_FILE = os.path.join(DATA_DIR, "ai_memory.json")

# Ensure writable data directory exists
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR, exist_ok=True)

# ----------------------------------------------------------
# AI STORAGE & TOOLS
# ----------------------------------------------------------
def load_ai_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except: pass
    return {}

def save_ai_memory(memory):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, indent=2, ensure_ascii=False)

def retrieve_relevant_memory(user_id, query, top_k=3):
    mem = load_ai_memory()
    history = mem.get(user_id, [])
    if not history:
        return ""

    pairs = []
    for i, msg in enumerate(history):
        if msg["role"] == "user":
            reply = history[i+1]["content"] if i+1 < len(history) and history[i+1]["role"] == "assistant" else ""
            pairs.append((msg["content"], reply))

    if not pairs:
        return ""

    recent_pairs = pairs[-top_k:]
    lines = []
    for u, a in recent_pairs:
        lines.append(f"Past Q: {u}\nPast A: {a}")
    return "\n\n".join(lines)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

def call_gemini_api(messages: List[dict], api_key: str, temperature: float = 0.4, use_pro: bool = False) -> str:
    model_name = "gemini-1.5-pro" if use_pro else "gemini-1.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    
    contents = []
    system_instruction = None
    
    for msg in messages:
        role = msg.get("role")
        content = msg.get("content", "")
        
        if role == "system":
            system_instruction = {
                "parts": [{"text": content}]
            }
        elif role == "assistant":
            contents.append({
                "role": "model",
                "parts": [{"text": content}]
            })
        else: # user
            contents.append({
                "role": "user",
                "parts": [{"text": content}]
            })
    
    payload = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature
        }
    }
    if system_instruction:
        payload["systemInstruction"] = system_instruction
        
    headers = {"Content-Type": "application/json"}
    res = requests.post(url, json=payload, headers=headers, timeout=60)
    res.raise_for_status()
    result = res.json()
    
    return result["candidates"][0]["content"]["parts"][0]["text"].strip()

def call_openai_api(messages: List[dict], api_key: str, temperature: float = 0.4, use_pro: bool = False) -> str:
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    model = "gpt-4o" if use_pro else "gpt-4o-mini"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature
    }
    res = requests.post(url, json=payload, headers=headers, timeout=60)
    res.raise_for_status()
    result = res.json()
    return result["choices"][0]["message"]["content"].strip()

def call_anthropic_api(messages: List[dict], api_key: str, temperature: float = 0.4, use_pro: bool = False) -> str:
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    model = "claude-3-5-sonnet-20241022" if use_pro else "claude-3-5-haiku-20241022"
    
    system_prompt = ""
    anthropic_messages = []
    for msg in messages:
        if msg.get("role") == "system":
            system_prompt = msg.get("content", "")
        else:
            role = "assistant" if msg.get("role") == "assistant" else "user"
            anthropic_messages.append({
                "role": role,
                "content": msg.get("content", "")
            })
            
    payload = {
        "model": model,
        "max_tokens": 4096,
        "messages": anthropic_messages,
        "temperature": temperature
    }
    if system_prompt:
        payload["system"] = system_prompt
        
    res = requests.post(url, json=payload, headers=headers, timeout=60)
    res.raise_for_status()
    result = res.json()
    return result["content"][0]["text"].strip()

def ollama_chat(messages: List[dict], model: Optional[str] = None, temperature: float = 0.4):
    use_pro = model in (OLLAMA_RESEARCH_MODEL, OLLAMA_REPORT_MODEL)
    
    # 1. Try Gemini
    if GEMINI_API_KEY:
        try:
            return call_gemini_api(messages, GEMINI_API_KEY, temperature, use_pro)
        except Exception as e:
            print(f"Gemini API error, trying next provider: {e}")
            
    # 2. Try OpenAI
    if OPENAI_API_KEY:
        try:
            return call_openai_api(messages, OPENAI_API_KEY, temperature, use_pro)
        except Exception as e:
            print(f"OpenAI API error, trying next provider: {e}")
            
    # 3. Try Anthropic
    if ANTHROPIC_API_KEY:
        try:
            return call_anthropic_api(messages, ANTHROPIC_API_KEY, temperature, use_pro)
        except Exception as e:
            print(f"Anthropic API error, trying next provider: {e}")
            
    # 4. Fallback to Ollama
    payload = {
        "model": model or OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature
        }
    }

    response = requests.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload, timeout=120)
    response.raise_for_status()
    data = response.json()
    return data.get("message", {}).get("content", "").strip()

def ollama_available():
    if GEMINI_API_KEY or OPENAI_API_KEY or ANTHROPIC_API_KEY:
        return True
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=8)
        return response.status_code == 200
    except Exception:
        return False

def _extract_domain(url: str) -> str:
    match = re.match(r"https?://([^/]+)", url or "")
    return match.group(1).lower() if match else ""

def _trusted_domain_score(domain: str) -> int:
    trusted_keywords = [
        ".gov", ".edu", ".org",
        "fao.org", "who.int", "usda.gov", "ifad.org",
        "cgiar.org", "worldbank.org", "afdb.org",
        "sciencedirect.com", "nature.com", "springer.com",
        "un.org", "ec.europa.eu"
    ]
    score = 0
    for keyword in trusted_keywords:
        if keyword in domain:
            score += 2
    if domain.endswith(".gov") or domain.endswith(".edu"):
        score += 2
    return score

def _dedupe_rank_sources(items: List[dict], max_sources: int) -> List[dict]:
    seen = set()
    ranked = []
    for item in items:
        url = item.get("url", "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        domain = _extract_domain(url)
        item["domain"] = domain
        item["_score"] = _trusted_domain_score(domain)
        ranked.append(item)

    ranked.sort(key=lambda x: x["_score"], reverse=True)
    trimmed = ranked[:max_sources]
    for idx, item in enumerate(trimmed, start=1):
        item["id"] = idx
        item.pop("_score", None)
    return trimmed

def web_search(query: str, max_results: int = 8) -> List[dict]:
    if not RESEARCH_WEB_ENABLED:
        return []
    try:
        from duckduckgo_search import DDGS
    except Exception:
        return []

    sources = []
    try:
        with DDGS() as ddgs:
            for result in ddgs.text(query, max_results=max_results):
                sources.append({
                    "title": result.get("title", "Untitled"),
                    "url": result.get("href", ""),
                    "snippet": result.get("body", ""),
                })
    except Exception:
        return []
    return _dedupe_rank_sources(sources, RESEARCH_MAX_SOURCES)

def _format_sources_for_prompt(sources: List[dict]) -> str:
    lines = []
    for src in sources:
        lines.append(
            f"[{src['id']}] {src.get('title', 'Untitled')}\nURL: {src.get('url', '')}\nSnippet: {src.get('snippet', '')}\n"
        )
    return "\n".join(lines)

def synthesize_with_sources(query: str, role_prompt: str, history: Optional[List[dict]], sources: List[dict], memory_context: str = "") -> str:
    source_block = _format_sources_for_prompt(sources) if sources else "No web sources available."
    prompt = (
        f"User question:\n{query}\n\n"
        f"Relevant memory:\n{memory_context or 'None'}\n\n"
        f"Sources:\n{source_block}\n\n"
        "Instructions:\n"
        "- Answer clearly and practically for farm operations.\n"
        "- Use inline citations like [1], [2] for web-based claims.\n"
        "- If sources are weak or missing, say so briefly.\n"
    )
    messages = [{"role": "system", "content": role_prompt}]
    for msg in (history or [])[-6:]:
        messages.append({"role": msg.get("role"), "content": msg.get("content")})
    messages.append({"role": "user", "content": prompt})
    return ollama_chat(messages, model=OLLAMA_RESEARCH_MODEL, temperature=0.3)

def fallback_research_answer(query: str, sources: List[dict]) -> str:
    if not sources:
        return (
            "I could not access live sources right now, and the local AI model is unavailable. "
            "Please try again shortly or connect Ollama."
        )
    lines = [f"Quick research summary for: {query}"]
    for src in sources[:3]:
        lines.append(f"- {src.get('title', 'Source')} [{src.get('id', '?')}]")
        snippet = (src.get("snippet", "") or "").strip()
        if snippet:
            lines.append(f"  {snippet[:220]}")
    lines.append("These points are extractive from web snippets; verify critical decisions with full source pages.")
    return "\n".join(lines)

def fallback_general_answer(mode: str, message: str, memory_context: str = "") -> str:
    mode_key = (mode or "assistant").lower()
    intro_map = {
        "agronomist": "I can still help with a practical agronomy checklist while AI generation is temporarily unavailable.",
        "vet": "I can still help with a conservative livestock health checklist while AI generation is temporarily unavailable.",
        "analyst": "I can still help with a structured farm business checklist while AI generation is temporarily unavailable.",
        "assistant": "I can still help with a practical farm task checklist while AI generation is temporarily unavailable."
    }
    intro = intro_map.get(mode_key, intro_map["assistant"])
    lines = [intro, "", f"Your request: {message.strip() or 'No message provided.'}"]
    if memory_context:
        lines.append("")
        lines.append("Recent context:")
        lines.append(memory_context[:420])

    if mode_key == "vet":
        lines.extend([
            "",
            "Immediate actions:",
            "- Isolate any visibly sick animal.",
            "- Record symptoms, temperature, appetite, and stool changes.",
            "- Ensure clean water and dry shelter.",
            "- Contact a certified veterinarian for diagnosis and treatment."
        ])
    elif mode_key == "agronomist":
        lines.extend([
            "",
            "Immediate actions:",
            "- Check soil moisture and visible plant stress by field zone.",
            "- Verify fertilizer timing and dosage records.",
            "- Inspect pest pressure and isolate hotspot rows.",
            "- Prioritize actions with the highest yield risk first."
        ])
    elif mode_key == "analyst":
        lines.extend([
            "",
            "Immediate actions:",
            "- List top 3 cost drivers this week (feed, labor, logistics).",
            "- Compare expected sale price vs break-even price.",
            "- Delay non-critical spending until margin is positive.",
            "- Review inventory turnover and cash runway for 30 days."
        ])
    else:
        lines.extend([
            "",
            "Immediate actions:",
            "- Prioritize today’s tasks by animal welfare and cash impact.",
            "- Confirm feed, water, and medication stocks.",
            "- Log key metrics (production, mortality, spend, sales).",
            "- Plan tomorrow’s top 3 actions before close of day."
        ])

    return "\n".join(lines)

def fallback_short_summary(text: str) -> str:
    compact = " ".join((text or "").split())
    if not compact:
        return "No summary available."
    return compact[:320] + ("..." if len(compact) > 320 else "")

def fallback_keypoints(text: str, max_points: int = 5) -> str:
    raw_parts = re.split(r"[.\n;]+", text or "")
    points = []
    for part in raw_parts:
        item = " ".join(part.split()).strip(" -")
        if len(item) > 18:
            points.append(item)
        if len(points) >= max_points:
            break
    if not points:
        return "- No key points found."
    return "\n".join([f"- {p}" for p in points])

def send_report_via_email(subject: str, markdown_report: str, recipient: str) -> str:
    if not EMAIL_USER or not EMAIL_PASSWORD:
        return "Email credentials are not configured."
    target = recipient or EMAIL_USER
    try:
        message = MIMEMultipart()
        message["From"] = EMAIL_USER
        message["To"] = target
        message["Subject"] = subject
        message.attach(MIMEText(markdown_report, "plain", "utf-8"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=12) as server:
            server.login(EMAIL_USER, EMAIL_PASSWORD)
            server.send_message(message)
        return "success"
    except Exception as exc:
        return f"Email error: {exc}"

def generate_farm_report_pptx(data):
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
        prs = Presentation()
        
        # Title Slide
        slide = prs.slides.add_slide(prs.slide_layouts[0])
        slide.shapes.title.text = data.get("title", "Farm Status Report")
        slide.placeholders[1].text = f"Generated by AgriTech AI\nDate: {datetime.now().strftime('%Y-%m-%d')}"
        
        # Content Slides
        for s in data.get("slides", []):
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            slide.shapes.title.text = s.get("title", "Topic")
            tf = slide.placeholders[1].text_frame
            for b in s.get("bullets", []):
                p = tf.add_paragraph()
                p.text = b
                p.level = 0
        
        filename = f"farm_report_{int(time.time())}.pptx"
        save_path = os.path.join(DATA_DIR, filename)
        prs.save(save_path)
        return filename
    except Exception as e:
        print(f"PPTX Error: {e}")
        return None

def generate_farm_report_pdf(data):
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.lib.units import mm

        filename = f"farm_report_{int(time.time())}.pdf"
        save_path = os.path.join(DATA_DIR, filename)

        c = canvas.Canvas(save_path, pagesize=A4)
        width, height = A4
        y = height - 20 * mm

        def write_line(text, size=11, gap=7 * mm):
            nonlocal y
            c.setFont("Helvetica", size)
            c.drawString(18 * mm, y, text)
            y -= gap

        title = data.get("title", "Farm Status Report")
        write_line(title, size=16, gap=10 * mm)
        write_line(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", size=10, gap=10 * mm)

        for slide in data.get("slides", []):
            section_title = slide.get("title", "Section")
            bullets = slide.get("bullets", [])

            if y < 35 * mm:
                c.showPage()
                y = height - 20 * mm

            write_line(section_title, size=13, gap=8 * mm)
            for bullet in bullets:
                text = f"- {bullet}"
                if len(text) > 105:
                    text = text[:102] + "..."
                write_line(text, size=11, gap=6 * mm)
            y -= 2 * mm

        c.save()
        return filename
    except Exception as e:
        print(f"PDF Error: {e}")
        return None

def generate_farm_report_text(data):
    try:
        filename = f"farm_report_{int(time.time())}.txt"
        save_path = os.path.join(DATA_DIR, filename)
        lines = [data.get("title", "Farm Status Report"), ""]
        for slide in data.get("slides", []):
            lines.append(slide.get("title", "Topic"))
            for bullet in slide.get("bullets", []):
                lines.append(f"- {bullet}")
            lines.append("")
        with open(save_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines).strip() + "\n")
        return filename
    except Exception as e:
        print(f"Text report fallback error: {e}")
        return None

def build_fallback_report_data(topic: str):
    safe_topic = (topic or "Farm Status Report").strip() or "Farm Status Report"
    return {
        "title": safe_topic,
        "slides": [
            {
                "title": "Current Situation",
                "bullets": [
                    f"Topic: {safe_topic}",
                    "Review herd health indicators and active treatment plans.",
                    "Check feed inventory, input costs, and labor availability."
                ]
            },
            {
                "title": "Immediate Actions (Next 7 Days)",
                "bullets": [
                    "Prioritize preventive health checks and vaccination schedule.",
                    "Track feed usage daily and reduce avoidable wastage.",
                    "Record production and expense trends for decision support."
                ]
            },
            {
                "title": "30-Day Strategy",
                "bullets": [
                    "Set measurable production and cost targets.",
                    "Evaluate market pricing before major sales decisions.",
                    "Run weekly review meetings and adjust farm operations quickly."
                ]
            }
        ]
    }

# ==================== HEALTH CHECK ====================
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "ollama_reachable": ollama_available(),
        "research_web_enabled": RESEARCH_WEB_ENABLED
    }

# ==================== OAUTH ENDPOINTS ====================
@app.get("/auth/google/login")
async def google_login(request: Request, next: Optional[str] = "/"):
    # Determine the frontend origin to redirect back to
    referer = request.headers.get("referer")
    if referer:
        from urllib.parse import urlparse
        parsed = urlparse(referer)
        origin = f"{parsed.scheme}://{parsed.netloc}"
    else:
        origin = ""
        
    state_data = {
        "origin": origin,
        "next": next
    }
    state = json.dumps(state_data)
    
    # Standard Google OAuth 2.0 Auth URL
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "offline",
        "prompt": "consent"
    }
    
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        # Fallback to dev fast-track login if Google Credentials are not configured
        target_origin = origin or ("http://127.0.0.1:5500" if "127.0.0.1" in request.headers.get("host", "") or "localhost" in request.headers.get("host", "") else "")
        redirect_url = f"{target_origin}/?token=dev-google-token&user=Google-Farmer"
        return RedirectResponse(redirect_url)
        
    auth_url = f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}"
    return RedirectResponse(auth_url)

@app.get("/auth/google/callback")
async def google_callback(code: Optional[str] = None, state: Optional[str] = None, error: Optional[str] = None):
    # Parse state to find where to redirect back
    origin = ""
    next_path = "/"
    if state:
        try:
            state_data = json.loads(state)
            origin = state_data.get("origin", "")
            next_path = state_data.get("next", "/")
        except:
            pass

    if error:
        redirect_url = f"{origin}/?auth_error={error}"
        return RedirectResponse(redirect_url)

    if not code:
        redirect_url = f"{origin}/?auth_error=missing_code"
        return RedirectResponse(redirect_url)

    # Exchange OAuth code for token
    token_url = "https://oauth2.googleapis.com/token"
    data = {
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code"
    }
    
    try:
        token_res = requests.post(token_url, data=data, timeout=10)
        token_res.raise_for_status()
        token_data = token_res.json()
        access_token = token_data.get("access_token")
        
        if not access_token:
            raise Exception("No_access_token_returned")
            
        # Get user profile details
        userinfo_url = "https://www.googleapis.com/oauth2/v3/userinfo"
        userinfo_res = requests.get(userinfo_url, headers={"Authorization": f"Bearer {access_token}"}, timeout=10)
        userinfo_res.raise_for_status()
        user_profile = userinfo_res.json()
        
        user_name = user_profile.get("given_name") or user_profile.get("name") or "Farmer"
        user_email = user_profile.get("email") or "farmer@agritech.farm"
        
        # Redirect back to frontend with token and user parameters
        import urllib.parse
        safe_name = urllib.parse.quote(user_name)
        
        # Generate a mock token for local session
        session_token = f"oauth-{access_token[-20:] if len(access_token) > 20 else access_token}"
        
        redirect_url = f"{origin}/?token={session_token}&user={safe_name}"
        return RedirectResponse(redirect_url)
        
    except Exception as exc:
        import urllib.parse
        err_msg = urllib.parse.quote(str(exc).replace(" ", "_"))
        redirect_url = f"{origin}/?auth_error={err_msg}"
        return RedirectResponse(redirect_url)


# ==================== DATA MODELS ====================
class NutritionRequest(BaseModel):
    species: str
    weight_kg: float
    life_stage: str = "maintenance"

class DiagnosisRequest(BaseModel):
    symptoms: List[str]
    species: Optional[str] = None

class AnimalRequest(BaseModel):
    name: str
    type: str
    weight_kg: float

class HerdResponse(BaseModel):
    id: str
    name: str
    type: str
    weight_kg: float
    status: str

class AIChatRequest(BaseModel):
    message: str
    user_id: Optional[str] = "default_user"
    mode: Optional[str] = "agronomist"
    history: Optional[List[dict]] = []

class ReportRequest(BaseModel):
    topic: str
    user_id: Optional[str] = "default_user"

class Citation(BaseModel):
    id: int
    title: str
    url: str
    snippet: Optional[str] = None
    domain: Optional[str] = None

class ResearchRequest(BaseModel):
    query: str
    email: Optional[str] = None
    user_id: Optional[str] = "default_user"

class ReportData(BaseModel):
    short_summary: str
    markdown_report: str
    follow_up_questions: List[str]
    citations: List[Citation] = []
    warnings: List[str] = []

class SummarizeRequest(BaseModel):
    text: str

class ExtractKeyPointsRequest(BaseModel):
    text: str

# ==================== LIVESTOCK DATA ====================
SPECIES_DATA = {
    "cattle": {"dmi_multiplier": 0.025, "name": "Cattle", "default_weight": 450.0},
    "sheep": {"dmi_multiplier": 0.04, "name": "Sheep", "default_weight": 50.0},
    "goat": {"dmi_multiplier": 0.03, "name": "Goat", "default_weight": 50.0},
    "pigs": {"dmi_multiplier": 0.035, "name": "Pigs", "default_weight": 100.0},
    "poultry (broilers/layers)": {"dmi_multiplier": 0.05, "name": "Poultry", "default_weight": 2.0},
    "rabbit": {"dmi_multiplier": 0.045, "name": "Rabbit", "default_weight": 3.0},
    "horse": {"dmi_multiplier": 0.02, "name": "Horse", "default_weight": 500.0},
    "donkey": {"dmi_multiplier": 0.02, "name": "Donkey", "default_weight": 200.0},
    "camel": {"dmi_multiplier": 0.015, "name": "Camel", "default_weight": 600.0},
    "turkey": {"dmi_multiplier": 0.045, "name": "Turkey", "default_weight": 8.0},
    "fish farming": {"dmi_multiplier": 0.02, "name": "Fish (Aquaculture)", "default_weight": 0.5},
}

# ==================== DISEASE DATABASE ====================
DISEASES = {
    "babesiosis": {
        "name": "Babesiosis (Redwater)",
        "symptoms": ["fever", "dark urine", "anemia"],
        "severity": "high",
        "treatment": "Administer diminazene aceturate and contact vet."
    },
    "fmd": {
        "name": "Foot and Mouth Disease (FMD)",
        "symptoms": ["fever", "salivation", "lameness", "udder lesions", "blisters on mouth/feet"],
        "severity": "critical",
        "treatment": "Quarantine animal immediately. Report to local authorities."
    },
    "anthrax": {
        "name": "Anthrax",
        "symptoms": ["fever", "depression", "sudden death", "blood from orifices"],
        "severity": "extreme",
        "treatment": "DO NOT TOUCH CARCASS. Report to health officials immediately."
    },
    "pneumonia": {
        "name": "Pneumonia / Respiratory Infection",
        "symptoms": ["coughing", "nasal discharge", "fever"],
        "severity": "medium",
        "treatment": "Keep in a dry, ventilated area. Check for antibiotics with a vet."
    },
    "mastitis": {
        "name": "Mastitis",
        "symptoms": ["swollen udder", "clotted milk", "fever", "udder lesions"],
        "severity": "medium",
        "treatment": "Strip milk frequently. Use intramammary antibiotics."
    }
}

# ==================== HEALTH SCHEDULES ====================
HEALTH_SCHEDULES = {
    "cattle": [
        {"task": "FMD Vaccine", "frequency": "Every 6 Months", "importance": "High"},
        {"task": "Anthrax & Black Quarter", "frequency": "Annual", "importance": "Critical"},
        {"task": "Brucellosis (Heifers)", "frequency": "Once (4-8 months old)", "importance": "High"},
        {"task": "Lumpy Skin Disease", "frequency": "Annual", "importance": "High"},
        {"task": "Deworming", "frequency": "Every 3-4 Months", "importance": "Essential"},
        {"task": "Tick Control (Spraying/Dipping)", "frequency": "Weekly/Bi-weekly", "importance": "Essential"}
    ],
    "sheep": [
        {"task": "PPR Vaccine", "frequency": "Annual", "importance": "Critical"},
        {"task": "Enterotoxemia", "frequency": "Twice a Year", "importance": "High"},
        {"task": "Deworming", "frequency": "Every 3 Months", "importance": "Essential"},
        {"task": "Hoof Trimming", "frequency": "Every 2-3 Months", "importance": "Essential"}
    ],
    "goat": [
        {"task": "PPR Vaccine", "frequency": "Annual", "importance": "Critical"},
        {"task": "CCPP", "frequency": "Annual", "importance": "High"},
        {"task": "Enterotoxemia", "frequency": "Twice a Year", "importance": "High"},
        {"task": "Deworming", "frequency": "Every 3 Months", "importance": "Essential"},
        {"task": "Hoof Trimming", "frequency": "Every 2-3 Months", "importance": "Essential"}
    ],
    "pigs": [
        {"task": "Swine Fever", "frequency": "Annual", "importance": "Critical"},
        {"task": "FMD Vaccine", "frequency": "Every 6 Months", "importance": "High"},
        {"task": "Parvovirus/Lepto/Erysipelas", "frequency": "Every 6 Months", "importance": "High"},
        {"task": "Iron Injection (Piglets)", "frequency": "Day 3 of life", "importance": "Critical"},
        {"task": "Deworming", "frequency": "Every 4 Months", "importance": "Essential"}
    ],
    "rabbit": [
        {"task": "Viral Hemorrhagic Disease", "frequency": "Annual", "importance": "Critical"},
        {"task": "Myxomatosis", "frequency": "Every 6-12 Months", "importance": "High"},
        {"task": "Coccidiosis Prevention", "frequency": "Monthly in water", "importance": "High"},
        {"task": "Deworming", "frequency": "Every 3 Months", "importance": "Medium"}
    ],
    "horse": [
        {"task": "Tetanus & Influenza", "frequency": "Annual", "importance": "Critical"},
        {"task": "Rabies", "frequency": "Annual", "importance": "High"},
        {"task": "West Nile Virus", "frequency": "Annual", "importance": "High"},
        {"task": "Dental Floating", "frequency": "Annual", "importance": "Essential"},
        {"task": "Hoof Trimming/Shoeing", "frequency": "Every 6-8 Weeks", "importance": "Essential"}
    ],
    "fish farming": [
        {"task": "Water Quality Testing (pH, Ammonia, DO)", "frequency": "Daily/Weekly", "importance": "Critical"},
        {"task": "Pond/Tank Cleaning", "frequency": "Monthly", "importance": "High"},
        {"task": "Disease/Parasite Inspection", "frequency": "Weekly", "importance": "High"},
        {"task": "Feed Conversion Ratio Review", "frequency": "Monthly", "importance": "Essential"}
    ],
}

# ==================== API ENDPOINTS: NUTRITION ====================
@app.post("/api/nutrition")
async def calculate_nutrition(req: NutritionRequest):
    """Calculate Dry Matter Intake (DMI) and feed recommendations"""
    try:
        species_key = req.species.lower()
        if species_key not in SPECIES_DATA:
            raise HTTPException(status_code=400, detail=f"Species '{req.species}' not found")
        
        species_info = SPECIES_DATA[species_key]
        dmi_multiplier = species_info["dmi_multiplier"]
        
        # Adjust multiplier based on life stage
        stage = req.life_stage.lower()
        if stage == "growth":
            dmi_multiplier *= 1.2
        elif stage == "lactation (high yield)":
            dmi_multiplier *= 1.4
        elif stage == "lactation (low yield)":
            dmi_multiplier *= 1.15
        # maintenance uses base multiplier
        
        dmi = req.weight_kg * dmi_multiplier
        
        # Calculate feed breakdown
        roughage_ratio = 0.7 if stage == "maintenance" else 0.6 if stage == "growth" else 0.5
        concentrate_ratio = 1.0 - roughage_ratio
        
        roughage_kg = dmi * roughage_ratio
        concentrate_kg = dmi * concentrate_ratio
        
        return {
            "species": species_info["name"],
            "weight_kg": req.weight_kg,
            "life_stage": req.life_stage,
            "daily_dmi_kg": round(dmi, 2),
            "roughage": {
                "percentage": round(roughage_ratio * 100, 1),
                "kg": round(roughage_kg, 2),
                "includes": "Hay, Grass, Silage, Crop residues"
            },
            "concentrate": {
                "percentage": round(concentrate_ratio * 100, 1),
                "kg": round(concentrate_kg, 2),
                "includes": "Grains, Dairy Meal, Protein Cakes, Minerals"
            },
            "calculated_at": datetime.now().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== API ENDPOINTS: DIAGNOSIS ====================
@app.post("/api/diagnosis")
async def diagnose_disease(req: DiagnosisRequest):
    """Analyze symptoms and suggest potential diseases"""
    try:
        symptoms_lower = [s.lower() for s in req.symptoms]
        matches = []
        
        for disease_code, disease_info in DISEASES.items():
            matching_symptoms = [s for s in disease_info["symptoms"] if s in symptoms_lower]
            if matching_symptoms:
                match_percentage = (len(matching_symptoms) / len(disease_info["symptoms"])) * 100
                matches.append({
                    "disease_code": disease_code,
                    "disease_name": disease_info["name"],
                    "match_percentage": round(match_percentage, 1),
                    "severity": disease_info["severity"],
                    "treatment": disease_info["treatment"],
                    "matching_symptoms": matching_symptoms
                })
        
        # Sort by match percentage
        matches.sort(key=lambda x: x["match_percentage"], reverse=True)
        
        # Add AI analysis via Ollama
        ai_analysis = None
        try:
            prompt = f"A farmer's {req.species or 'animal'} is showing the following symptoms: {', '.join(req.symptoms)}. Based on veterinary knowledge, what could be the likely cause and recommended immediate actions? Keep the response concise, informative, and under 4 short sentences."
            ai_analysis = ollama_chat(
                [
                    {"role": "system", "content": "You are an expert veterinary AI. Provide safe, actionable preliminary advice."},
                    {"role": "user", "content": prompt}
                ],
                model=OLLAMA_DIAGNOSIS_MODEL,
                temperature=0.2
            )
        except Exception as e:
            ai_analysis = f"AI analysis temporarily unavailable ({str(e)})"
        
        return {
            "species": req.species or "Unknown",
            "symptoms_analyzed": symptoms_lower,
            "potential_diseases": matches[:3],
            "ai_analysis": ai_analysis,
            "disclaimer": "⚠️ This tool is for informational purposes only. Always consult a certified veterinarian for definitive medical advice."
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== API ENDPOINTS: AI FARM ASSISTANT ====================
@app.post("/api/ai/chat")
async def ai_chat(req: AIChatRequest):
    """Smarter AI Farm Expert with local memory and Ollama"""
    try:
        # 1. Retrieve Memory
        past_context = retrieve_relevant_memory(req.user_id, req.message)

        # 2. Mode-Specific System Prompts
        prompts = {
            "agronomist": "You are a senior Agronomist. Provide expert advice on crops, soil, and general farming.",
            "vet": "You are a professional Veterinarian. Focus on livestock health, disease prevention, and treatment.",
            "analyst": "You are a Farm Business Analyst. Help with market prices, budgeting, and scaling operations.",
            "assistant": "You are a helpful Farm Assistant. Help with daily tasks, schedules, and reminders."
        }
        system_prompt = prompts.get(req.mode, prompts["agronomist"])
        system_prompt += " Use the provided context to give a precise and helpful response."

        query_lower = req.message.lower()
        web_intent_terms = ("price", "market", "news", "latest", "today", "export", "import", "forecast")
        should_research = req.mode == "analyst" or any(term in query_lower for term in web_intent_terms)
        citations = []
        warnings = []
        research_used = False

        if should_research:
            citations = web_search(req.message, max_results=max(RESEARCH_MAX_SOURCES, 6))
            research_used = len(citations) > 0
            if not citations:
                warnings.append("Web research unavailable; response generated without live sources.")
            try:
                answer = synthesize_with_sources(
                    query=req.message,
                    role_prompt=system_prompt,
                    history=req.history,
                    sources=citations,
                    memory_context=past_context
                )
            except Exception:
                warnings.append("Ollama is unavailable; using extractive research fallback.")
                answer = fallback_research_answer(req.message, citations)
        else:
            full_prompt = f"User Question: {req.message}\n\n"
            if past_context:
                full_prompt += f"Related Past Info:\n{past_context}\n\n"
            messages = [{"role": "system", "content": system_prompt}]
            for msg in req.history[-6:]: # Keep last 6 for context
                messages.append({"role": msg.get("role"), "content": msg.get("content")})
            messages.append({"role": "user", "content": full_prompt})
            try:
                answer = ollama_chat(messages, model=OLLAMA_MODEL, temperature=0.4)
            except Exception:
                warnings.append("Ollama is unavailable; using local fallback guidance.")
                answer = fallback_general_answer(req.mode or "assistant", req.message, past_context)

        # 3. Save to Memory
        mem = load_ai_memory()
        user_mem = mem.get(req.user_id, [])
        user_mem.extend([{"role": "user", "content": req.message}, {"role": "assistant", "content": answer}])
        mem[req.user_id] = user_mem[-20:] # Limit to 20 messages
        save_ai_memory(mem)

        return {
            "response": answer,
            "citations": citations,
            "research_used": research_used,
            "warnings": warnings
        }
    except Exception as e:
        print(f"Chat Error: {e}")
        return {
            "response": "Sorry, I encountered an error while processing your request.",
            "citations": [],
            "research_used": False,
            "warnings": [str(e)]
        }

@app.post("/api/ai/generate-report")
async def ai_report(req: ReportRequest):
    """Generate a PPTX Farm Report using AI"""
    try:
        # Use AI to structure the slides
        prompt = f"Generate a detailed structure for a PowerPoint presentation about: {req.topic}. Output ONLY a JSON object with 'title' (string) and 'slides' (array of objects with 'title' and 'bullets' array). No markdown formatting."
        try:
            content = ollama_chat(
                [{"role": "user", "content": prompt}],
                model=OLLAMA_REPORT_MODEL,
                temperature=0.2
            )
            # Clean potential markdown
            if content.startswith("```"):
                content = content.split("```")[1].replace("json", "").strip()
            data = json.loads(content)
        except Exception:
            # Fallback so report generation still works when Ollama is unavailable
            data = build_fallback_report_data(req.topic)

        filename = generate_farm_report_pdf(data)
        if not filename:
            filename = generate_farm_report_pptx(data)
        if not filename:
            filename = generate_farm_report_text(data)

        if filename:
            return {"status": "success", "download_url": f"/api/download-report/{filename}"}
        raise Exception("Failed to generate report file")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/research", response_model=ReportData)
async def research_endpoint(req: ResearchRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="query is required")

    citations = web_search(req.query, max_results=max(RESEARCH_MAX_SOURCES, 6))
    warnings = []
    if not citations:
        warnings.append("No live web sources were retrieved.")

    report_prompt = (
        f"Create a farm-focused research report for:\n{req.query}\n\n"
        f"Sources:\n{_format_sources_for_prompt(citations) if citations else 'None'}\n\n"
        "Output with:\n"
        "1) Short summary (3-5 lines)\n"
        "2) Markdown report with headings and practical actions\n"
        "3) 3 follow-up questions\n"
        "Use inline citations like [1], [2] where relevant."
    )
    try:
        report_text = ollama_chat(
            [{"role": "user", "content": report_prompt}],
            model=OLLAMA_RESEARCH_MODEL,
            temperature=0.3
        )

        summary_prompt = f"Summarize this in 2-3 lines:\n\n{report_text}"
        short_summary = ollama_chat(
            [{"role": "user", "content": summary_prompt}],
            model=OLLAMA_RESEARCH_MODEL,
            temperature=0.2
        )

        followup_prompt = (
            f"Generate exactly 3 concise follow-up research questions based on this report:\n\n{report_text}\n\n"
            "Return one question per line with no numbering."
        )
        followups_raw = ollama_chat(
            [{"role": "user", "content": followup_prompt}],
            model=OLLAMA_RESEARCH_MODEL,
            temperature=0.2
        )
        follow_up_questions = [line.strip("- ").strip() for line in followups_raw.splitlines() if line.strip()][:3]
    except Exception:
        warnings.append("Ollama unavailable; generated extractive fallback report.")
        report_text = fallback_research_answer(req.query, citations)
        short_summary = fallback_short_summary(report_text)
        follow_up_questions = [
            "Which source has the most recent update date?",
            "What local market factors could change this outlook?",
            "What is the best action plan for the next 30 days?"
        ]

    if req.email:
        email_status = send_report_via_email(
            subject=f"AgriTech Research Report: {req.query[:80]}",
            markdown_report=report_text,
            recipient=req.email
        )
        if email_status != "success":
            warnings.append(email_status)

    return ReportData(
        short_summary=short_summary,
        markdown_report=report_text,
        follow_up_questions=follow_up_questions,
        citations=citations,
        warnings=warnings
    )

@app.post("/api/summarize")
async def summarize_endpoint(req: SummarizeRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="text is required")
    try:
        summary = ollama_chat(
            [{"role": "user", "content": f"Summarize this text in 3-5 concise sentences:\n\n{req.text}"}],
            model=OLLAMA_RESEARCH_MODEL,
            temperature=0.2
        )
    except Exception:
        summary = fallback_short_summary(req.text)
    return {"summary": summary}

@app.post("/api/keypoints")
async def keypoints_endpoint(req: ExtractKeyPointsRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="text is required")
    try:
        key_points = ollama_chat(
            [{"role": "user", "content": f"Extract 5 concise bullet-point key facts from this text:\n\n{req.text}"}],
            model=OLLAMA_RESEARCH_MODEL,
            temperature=0.2
        )
    except Exception:
        key_points = fallback_keypoints(req.text)
    return {"key_points": key_points}

@app.get("/api/download-report/{filename}")
async def download_report(filename: str):
    # Prevent path traversal by restricting to files directly under data/
    safe_name = os.path.basename(filename)
    data_dir = Path(DATA_DIR)
    candidate = (data_dir / safe_name).resolve()

    if data_dir.resolve() not in candidate.parents:
        raise HTTPException(status_code=400, detail="Invalid filename")

    if candidate.exists() and candidate.is_file():
        media_type = "application/octet-stream"
        if safe_name.lower().endswith(".pptx"):
            media_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        elif safe_name.lower().endswith(".pdf"):
            media_type = "application/pdf"
        elif safe_name.lower().endswith(".txt"):
            media_type = "text/plain; charset=utf-8"
        return FileResponse(
            str(candidate),
            media_type=media_type,
            filename=safe_name,
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}"',
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store"
            }
        )
    raise HTTPException(status_code=404, detail="File not found")

# ==================== API ENDPOINTS: SPECIES & DISEASES ====================
@app.get("/api/species")
async def get_species():
    """Get list of all livestock species"""
    return {
        "species": [
            {"code": code, "name": info["name"], "default_weight": info["default_weight"]} 
            for code, info in SPECIES_DATA.items()
        ]
    }

@app.get("/api/diseases")
async def get_diseases():
    """Get list of all diseases"""
    return {
        "diseases": [
            {
                "code": code,
                "name": info["name"],
                "symptoms": info["symptoms"],
                "severity": info["severity"],
                "treatment": info["treatment"]
            }
            for code, info in DISEASES.items()
        ]
    }

# ==================== API ENDPOINTS: HEALTH SCHEDULE ====================
@app.get("/api/health-schedule/{species}")
async def get_health_schedule(species: str):
    """Get health maintenance schedule for a species"""
    species_key = species.lower()
    if species_key not in HEALTH_SCHEDULES:
        raise HTTPException(status_code=404, detail=f"Schedule not found for {species}")
    
    return {
        "species": SPECIES_DATA.get(species_key, {}).get("name", species),
        "schedule": HEALTH_SCHEDULES[species_key]
    }

@app.get("/api/health-schedule")
async def get_all_schedules():
    """Get all health maintenance schedules"""
    schedules = {}
    for species_code, schedule in HEALTH_SCHEDULES.items():
        schedules[species_code] = {
            "name": SPECIES_DATA.get(species_code, {}).get("name", species_code),
            "schedule": schedule
        }
    return {"schedules": schedules}

# ==================== API ENDPOINTS: INVENTORY (Simple In-Memory) ====================
inventory_state = {
    "hay_kg": 500,
    "silage_kg": 200,
    "vaccines_doses": 10
}

@app.get("/api/inventory")
async def get_inventory():
    """Get current farm inventory"""
    return {
        "inventory": {
            "hay_kg": inventory_state["hay_kg"],
            "silage_kg": inventory_state["silage_kg"],
            "vaccines_doses": inventory_state["vaccines_doses"]
        },
        "total_supplies_kg": inventory_state["hay_kg"] + inventory_state["silage_kg"]
    }

@app.post("/api/inventory/feed")
async def feed_herd(amount_kg: float = 10):
    """Deduct hay from inventory when feeding herd"""
    if amount_kg <= 0:
        raise HTTPException(status_code=400, detail="amount_kg must be greater than 0")

    if inventory_state["hay_kg"] < amount_kg:
        raise HTTPException(status_code=400, detail="Not enough hay in inventory")
    
    inventory_state["hay_kg"] -= amount_kg
    return {
        "status": "success",
        "message": f"Fed herd with {amount_kg}kg of hay",
        "hay_remaining_kg": inventory_state["hay_kg"]
    }

# ==================== API ENDPOINTS: HERD MANAGEMENT (Simple In-Memory) ====================
herd_state = {}
herd_counter = 0

@app.get("/api/herd")
async def get_herd():
    """Get all animals in the herd"""
    return {
        "herd": list(herd_state.values()),
        "total": len(herd_state)
    }

@app.post("/api/herd")
async def add_animal(req: AnimalRequest):
    """Add new animal to the herd"""
    global herd_counter
    herd_counter += 1
    
    animal_id = f"animal_{herd_counter}"
    animal = {
        "id": animal_id,
        "name": req.name,
        "type": req.type,
        "weight_kg": req.weight_kg,
        "status": "Healthy",
        "added_at": datetime.now().isoformat()
    }
    herd_state[animal_id] = animal
    
    return {
        "status": "success",
        "message": f"Added {req.name} the {req.type} to your farm",
        "animal": animal
    }

@app.delete("/api/herd/{animal_id}")
async def remove_animal(animal_id: str):
    """Remove animal from the herd"""
    if animal_id not in herd_state:
        raise HTTPException(status_code=404, detail="Animal not found")
    
    animal = herd_state.pop(animal_id)
    return {
        "status": "success",
        "message": f"Removed {animal['name']} from your farm",
        "animal": animal
    }

@app.put("/api/herd/{animal_id}")
async def update_animal(animal_id: str, status: str = None, weight_kg: float = None):
    """Update animal status or weight"""
    if animal_id not in herd_state:
        raise HTTPException(status_code=404, detail="Animal not found")
    
    if status:
        herd_state[animal_id]["status"] = status
    if weight_kg:
        herd_state[animal_id]["weight_kg"] = weight_kg
    
    return {
        "status": "success",
        "animal": herd_state[animal_id]
    }

# ==================== ANALYTICS & TRACKING ====================
def _log_active_user(identifier: str):
    """Log active user to data/user_analytics.csv"""
    import csv
    
    analytics_dir = DATA_DIR
    log_path = os.path.join(analytics_dir, "user_analytics.csv")
    
    # Create directory if it doesn't exist
    if not os.path.exists(analytics_dir):
        os.makedirs(analytics_dir)
    
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Check if file exists and has content
    file_exists = os.path.exists(log_path) and os.path.getsize(log_path) > 0
    
    try:
        # Read first to check for duplicates (before opening for write)
        if file_exists:
            with open(log_path, "r") as check_f:
                reader = csv.DictReader(check_f)
                for row in reader:
                    if row.get("date") == today and row.get("email") == identifier:
                        return  # Already logged today
        
        # Now append the new entry
        with open(log_path, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["date", "email"])
            if not file_exists:
                writer.writeheader()
            writer.writerow({"date": today, "email": identifier})
    except Exception as e:
        print(f"Analytics logging error: {e}")

@app.get("/api/analytics")
async def get_analytics():
    """Get user analytics data"""
    import csv
    
    log_path = os.path.join(DATA_DIR, "user_analytics.csv")
    
    if not os.path.exists(log_path):
        return {
            "total_active_users": 0,
            "daily_active": [],
            "message": "Analytics data will appear once users start logging in"
        }
    
    try:
        daily_active = {}
        with open(log_path, "r") as f:
            reader = csv.DictReader(f)
            for row in reader:
                date = row.get("date")
                email = row.get("email")
                if date:
                    if date not in daily_active:
                        daily_active[date] = set()
                    if email:
                        daily_active[date].add(email)
        
        # Convert to list format
        daily_active_list = [
            {"date": date, "active_users": len(users)}
            for date, users in sorted(daily_active.items())
        ]
        
        total_users = len(set(
            email for users in daily_active.values() for email in users
        ))
        
        return {
            "total_active_users": total_users,
            "daily_active": daily_active_list,
            "today_count": len(daily_active.get(datetime.now().strftime("%Y-%m-%d"), set()))
        }
    except Exception as e:
        return {
            "error": str(e),
            "daily_active": []
        }

@app.get("/api/dashboard-summary")
async def get_dashboard_summary():
    """Get dashboard metrics summary"""
    return {
        "animals_count": len(herd_state),
        "supplies": {
            "hay_kg": inventory_state["hay_kg"],
            "silage_kg": inventory_state["silage_kg"],
            "vaccines_doses": inventory_state["vaccines_doses"]
        },
        "total_supplies_kg": inventory_state["hay_kg"] + inventory_state["silage_kg"],
        "upcoming_vaccinations": 5,
        "herd_health_status": "Good",
        "recent_activities": [
            "New animal added to the herd",
            "Weekly health index updated",
            "Farm supplies inventory checked"
        ]
    }


# ==================== CLERK BRIDGE (Streamlit handoff) ====================
@app.get("/auth/clerk-bridge", response_class=HTMLResponse)
async def clerk_sign_in_bridge():
    """
    Hosted Clerk sign-in (Google + email). On success, redirects to STREAMLIT_PUBLIC_URL with ?clerk_token=...
    Run FastAPI (see api/index.py __main__) and set CLERK_PUBLISHABLE_KEY, CLERK_ISSUER, CLERK_JWKS_URL, STREAMLIT_PUBLIC_URL.
    """
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "static", "clerk_bridge.html")
    if not os.path.exists(path):
        return HTMLResponse("<p>Missing static/clerk_bridge.html in project root.</p>", status_code=500)
    with open(path, "r", encoding="utf-8") as f:
        html = f.read()
    pk = os.getenv("CLERK_PUBLISHABLE_KEY", os.getenv("NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY", ""))
    redir = os.getenv("STREAMLIT_PUBLIC_URL", "http://127.0.0.1:8501")
    html = html.replace("__CLERK_PUBLISHABLE_KEY__", pk)
    html = html.replace("__STREAMLIT_REDIRECT_URL__", redir)
    return HTMLResponse(html)


# ==================== STATIC FILES ====================
# Mount root directory to serve index.html, app.js, style.css, etc.
# This must be at the end to avoid overriding /api and /auth routes
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app.mount("/", StaticFiles(directory=ROOT_DIR, html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
