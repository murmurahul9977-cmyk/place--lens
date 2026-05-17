from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os, logging, json, re, uuid
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime, timezone

from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY', '')

logging.basicConfig(level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = FastAPI()
api_router = APIRouter(prefix="/api")



class IdentifyRequest(BaseModel):
    image_base64: str
    mime_type: Optional[str] = "image/jpeg"

class IdentifyResult(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    identified: bool
    place_name: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None
    description: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    confidence: Optional[int] = None
    tags: List[str] = []
    reason: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class HistoryItem(BaseModel):
    id: str
    identified: bool
    place_name: Optional[str] = None
    country: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    confidence: Optional[int] = None
    thumbnail: Optional[str] = None
    created_at: datetime

SYSTEM_PROMPT = """You are an expert geographer and travel guide AI.
You will be given a photo. Identify the real-world location depicted.

Respond ONLY with a single valid JSON object. No markdown, no commentary.

Schema:
{
  "identified": boolean,
  "place_name": string | null,
  "country": string | null,
  "region": string | null,
  "description": string | null,
  "latitude": number | null,
  "longitude": number | null,
  "confidence": number,
  "tags": [string],
  "reason": string | null
}

Rules:
- If image does NOT depict a specific identifiable place, set identified=false with reason.
- Always include numeric lat/lng if you can name the place.
- Be honest about confidence. Do not invent locations.
"""

def _strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        if text.endswith("```"):
            text = text[:-3]
    return text.strip()

def _parse_json_loose(text: str) -> dict:
    cleaned = _strip_code_fences(text)
    try:
      def_parse_json_loose(text: str) -> dict:
    cleaned = _strip_code_fences(text)
    try:
        return json.loads(cleaned)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", cleaned)
        if not m: raise
        return json.loads(m.group(0))






@api_router.get("/")
async def root():
    return {"message": "Place Lens API"}

@api_router.post("/identify", response_model=IdentifyResult)
async def identify_place(payload: IdentifyRequest):
    if not EMERGENT_LLM_KEY:
        raise HTTPException(500, "LLM key not configured")
    if not payload.image_base64:
        raise HTTPException(400, "image_base64 required")

    raw_b64 = payload.image_base64
    if raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[-1]

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=str(uuid.uuid4()),
        system_message=SYSTEM_PROMPT,
    ).with_model("gemini", "gemini-2.5-pro")

    msg = UserMessage(
        text="Identify the place shown in this image and return the JSON exactly as specified.",
        file_contents=[ImageContent(image_base64=raw_b64)],
    )

    try:
        response_text = await chat.send_message(msg)
    except Exception as e:
        logger.exception("LLM call failed")
        raise HTTPException(502, f"AI service error: {e}")

    try:
        data = _parse_json_loose(response_text)
    except Exception:
        raise HTTPException(502, "Could not parse AI response")

    result = IdentifyResult(
        identified=bool(data.get("identified")),
        place_name=data.get("place_name"),
        country=data.get("country"),
        region=data.get("region"),
        description=data.get("description"),
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
        confidence=int(data.get("confidence") or 0),
        tags=data.get("tags") or [],
        reason=data.get("reason"),
    )

    doc = result.model_dump()
    doc["created_at"] = doc["created_at"].isoformat()
    doc["thumbnail"] = raw_b64[:80000]
    await db.identifications.insert_one(doc)
    return result

@api_router.get("/history", response_model=List[HistoryItem])
async def get_history(limit: int = 12):
    cursor = db.identifications.find({}, {
        "_id": 0, "id": 1, "identified": 1, "place_name": 1, "country": 1,
        "latitude": 1, "longitude": 1, "confidence": 1, "thumbnail": 1, "created_at": 1,
    }).sort("created_at", -1).limit(limit)
    items = []
    async for doc in cursor:
        if isinstance(doc.get("created_at"), str):
            try: doc["created_at"] = datetime.fromisoformat(doc["created_at"])
            except: doc["created_at"] = datetime.now(timezone.utc)
        items.append(doc)
    return items

app.include_router(api_router)
app.add_middleware(CORSMiddleware, allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"], allow_headers=["*"])

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()


