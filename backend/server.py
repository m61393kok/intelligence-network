from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends, UploadFile, File
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import httpx
import json
import base64

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI(title="THE WALL STREET INTELLIGENCE API")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============== MODELS ==============

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    role: str = "user"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserSession(BaseModel):
    model_config = ConfigDict(extra="ignore")
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    session_token: str
    expires_at: datetime
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class Topic(BaseModel):
    model_config = ConfigDict(extra="ignore")
    topic_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    category: str
    description: str
    virality_score: float
    strategic_value: float
    sources: List[str] = []
    status: str = "pending"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: Optional[str] = None

class Episode(BaseModel):
    model_config = ConfigDict(extra="ignore")
    episode_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    topic_id: Optional[str] = None
    hosts: List[str] = ["Alex Mercer", "Sophie Kade"]
    full_script: str
    audio_notes: str = ""
    audio_url: Optional[str] = None
    duration: Optional[float] = None
    status: str = "draft"
    publish_platforms: List[str] = []
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: Optional[str] = None

class ViralClip(BaseModel):
    model_config = ConfigDict(extra="ignore")
    clip_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    episode_id: str
    clip_title: str
    hook: str
    script: str
    duration: int = 30
    hashtags: List[str] = []
    audio_url: Optional[str] = None
    status: str = "draft"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PremiumContent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    content_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    episode_id: str
    title: str
    deep_dive: str
    frameworks: List[str] = []
    insights: List[str] = []
    status: str = "draft"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# Request/Response Models
class TopicGenerateRequest(BaseModel):
    count: int = 5
    categories: List[str] = ["AI", "Finance", "Technology", "Geopolitics", "Wealth"]

class ScriptGenerateRequest(BaseModel):
    topic_id: Optional[str] = None
    topic_title: str
    topic_description: str
    duration_minutes: int = 7

class ClipsExtractRequest(BaseModel):
    episode_id: str
    clip_count: int = 5

class PremiumGenerateRequest(BaseModel):
    episode_id: str

class TTSGenerateRequest(BaseModel):
    text: str
    voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    stability: float = 0.5
    similarity_boost: float = 0.75

class SessionRequest(BaseModel):
    session_id: str

# ============== AUTH HELPERS ==============

async def get_current_user(request: Request) -> Optional[User]:
    """Get current user from session token (cookie or header)"""
    session_token = request.cookies.get("session_token")
    if not session_token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_token = auth_header.split(" ")[1]
    
    if not session_token:
        return None
    
    session_doc = await db.user_sessions.find_one(
        {"session_token": session_token},
        {"_id": 0}
    )
    
    if not session_doc:
        return None
    
    expires_at = session_doc["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        return None
    
    user_doc = await db.users.find_one(
        {"user_id": session_doc["user_id"]},
        {"_id": 0}
    )
    
    if not user_doc:
        return None
    
    return User(**user_doc)

async def require_auth(request: Request) -> User:
    """Require authentication"""
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user

# ============== AUTH ENDPOINTS ==============

@api_router.post("/auth/session")
async def exchange_session(req: SessionRequest, response: Response):
    """Exchange Emergent session_id for user data and set cookie"""
    try:
        async with httpx.AsyncClient() as client_http:
            resp = await client_http.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": req.session_id}
            )
            
            if resp.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid session")
            
            session_data = resp.json()
        
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        existing_user = await db.users.find_one(
            {"email": session_data["email"]},
            {"_id": 0}
        )
        
        if existing_user:
            user_id = existing_user["user_id"]
            await db.users.update_one(
                {"user_id": user_id},
                {"$set": {
                    "name": session_data["name"],
                    "picture": session_data.get("picture")
                }}
            )
        else:
            user_doc = {
                "user_id": user_id,
                "email": session_data["email"],
                "name": session_data["name"],
                "picture": session_data.get("picture"),
                "role": "user",
                "created_at": datetime.now(timezone.utc).isoformat()
            }
            await db.users.insert_one(user_doc)
        
        session_token = session_data.get("session_token", str(uuid.uuid4()))
        expires_at = datetime.now(timezone.utc) + timedelta(days=7)
        
        session_doc = {
            "session_id": str(uuid.uuid4()),
            "user_id": user_id,
            "session_token": session_token,
            "expires_at": expires_at.isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.user_sessions.insert_one(session_doc)
        
        response.set_cookie(
            key="session_token",
            value=session_token,
            httponly=True,
            secure=True,
            samesite="none",
            path="/",
            max_age=7 * 24 * 60 * 60
        )
        
        user_doc = await db.users.find_one({"user_id": user_id}, {"_id": 0})
        return user_doc
        
    except httpx.HTTPError as e:
        logger.error(f"HTTP error during session exchange: {e}")
        raise HTTPException(status_code=500, detail="Session exchange failed")

@api_router.get("/auth/me")
async def get_me(user: User = Depends(require_auth)):
    """Get current authenticated user"""
    return user.model_dump()

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    """Logout user"""
    session_token = request.cookies.get("session_token")
    if session_token:
        await db.user_sessions.delete_many({"session_token": session_token})
    
    response.delete_cookie(key="session_token", path="/")
    return {"message": "Logged out successfully"}

# ============== AI CONTENT GENERATION ==============

async def generate_with_llm(system_message: str, user_message: str) -> str:
    """Generate content using OpenAI GPT-5.2 via Emergent LLM"""
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    
    api_key = os.environ.get("EMERGENT_LLM_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="LLM API key not configured")
    
    chat = LlmChat(
        api_key=api_key,
        session_id=str(uuid.uuid4()),
        system_message=system_message
    )
    chat.with_model("openai", "gpt-5.2")
    
    message = UserMessage(text=user_message)
    response = await chat.send_message(message)
    return response

@api_router.post("/topics/generate")
async def generate_topics(req: TopicGenerateRequest, request: Request):
    """Generate trending topics using AI"""
    user = await get_current_user(request)
    user_id = user.user_id if user else None
    
    system_message = """You are a top-tier global intelligence analyst for THE WALL STREET INTELLIGENCE podcast. 
    Generate trending, high-impact topics that elite listeners (founders, investors, AI operators) need to know.
    Focus on: AI, emerging technology, finance, wealth creation, geopolitics, global power shifts.
    Each topic must be authoritative, insider-level, and strategically valuable."""
    
    user_message = f"""Generate {req.count} trending topics for today's podcast episodes.
    Categories to focus on: {', '.join(req.categories)}
    
    For each topic provide:
    1. Title (curiosity-driven, authoritative)
    2. Category
    3. Description (why it matters NOW)
    4. Virality potential score (0-100)
    5. Strategic value score (0-100)
    
    Return as JSON array with keys: title, category, description, virality_score, strategic_value
    Return ONLY the JSON array, no other text."""
    
    try:
        response = await generate_with_llm(system_message, user_message)
        
        # Parse JSON from response
        json_str = response.strip()
        if json_str.startswith("```"):
            json_str = json_str.split("```")[1]
            if json_str.startswith("json"):
                json_str = json_str[4:]
        
        topics_data = json.loads(json_str)
        
        topics = []
        for t in topics_data:
            topic = Topic(
                title=t["title"],
                category=t["category"],
                description=t["description"],
                virality_score=float(t["virality_score"]),
                strategic_value=float(t["strategic_value"]),
                created_by=user_id
            )
            doc = topic.model_dump()
            doc["created_at"] = doc["created_at"].isoformat()
            await db.topics.insert_one(doc)
            topics.append(topic.model_dump())
        
        return {"topics": topics}
        
    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error: {e}")
        raise HTTPException(status_code=500, detail="Failed to parse AI response")
    except Exception as e:
        logger.error(f"Topic generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/topics")
async def list_topics(limit: int = 20, status: Optional[str] = None):
    """List all topics"""
    query = {}
    if status:
        query["status"] = status
    
    topics = await db.topics.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return {"topics": topics}

@api_router.post("/episodes/generate")
async def generate_episode_script(req: ScriptGenerateRequest, request: Request):
    """Generate full episode script with dual-host dialogue"""
    user = await get_current_user(request)
    user_id = user.user_id if user else None
    
    system_message = """You are the master scriptwriter for THE WALL STREET INTELLIGENCE podcast.
    Write cinematic, authoritative scripts for elite listeners: founders, investors, AI operators.
    
    Script structure:
    - Hook (0-15s): Shocking or insider-level statement
    - Intro (15-45s): Why the topic matters NOW
    - Main Dialogue (5-10 min): Two hosts - Alex Mercer (calm strategist) and Sophie Kade (provocative analyst)
      Layers: Surface event → Hidden dynamics → Power players → Strategic implications → Future trajectory
    - Intel Drop: Rare, actionable insight
    - Takeaways: 3-5 high-value points
    - Closing: Memorable thought-provoking statement
    
    Include [AUDIO CUE: description] markers for music, pauses, and emphasis."""
    
    user_message = f"""Write a complete {req.duration_minutes}-minute podcast episode script.
    
    Topic: {req.topic_title}
    Description: {req.topic_description}
    
    Hosts:
    - Alex Mercer (calm, strategic analyst voice)
    - Sophie Kade (sharp, provocative voice)
    
    Format each line as:
    [TIMESTAMP] SPEAKER: dialogue
    [AUDIO CUE: description]
    
    Make it cinematic with suspense, authority, and psychological hooks.
    Return ONLY the script, ready for voice generation."""
    
    try:
        script = await generate_with_llm(system_message, user_message)
        
        episode = Episode(
            title=req.topic_title,
            topic_id=req.topic_id,
            full_script=script,
            audio_notes="Cinematic pacing with strategic pauses. Alex: calm authority. Sophie: sharp intensity.",
            created_by=user_id
        )
        
        doc = episode.model_dump()
        doc["created_at"] = doc["created_at"].isoformat()
        await db.episodes.insert_one(doc)
        
        # Update topic status if provided
        if req.topic_id:
            await db.topics.update_one(
                {"topic_id": req.topic_id},
                {"$set": {"status": "scripted"}}
            )
        
        return episode.model_dump()
        
    except Exception as e:
        logger.error(f"Script generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/episodes")
async def list_episodes(limit: int = 20, status: Optional[str] = None):
    """List all episodes"""
    query = {}
    if status:
        query["status"] = status
    
    episodes = await db.episodes.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return {"episodes": episodes}

@api_router.get("/episodes/{episode_id}")
async def get_episode(episode_id: str):
    """Get single episode"""
    episode = await db.episodes.find_one({"episode_id": episode_id}, {"_id": 0})
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")
    return episode

@api_router.post("/clips/extract")
async def extract_viral_clips(req: ClipsExtractRequest, request: Request):
    """Extract viral clips from an episode"""
    episode = await db.episodes.find_one({"episode_id": req.episode_id}, {"_id": 0})
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")
    
    system_message = """You are a viral content strategist for THE WALL STREET INTELLIGENCE.
    Extract the most shareable, impactful moments from podcast scripts.
    Each clip must hook viewers in under 3 seconds and deliver insight in under 30 seconds.
    Create captions and hashtags optimized for TikTok, X, LinkedIn, and YouTube Shorts."""
    
    user_message = f"""Extract {req.clip_count} viral clips from this podcast script:

{episode['full_script'][:4000]}

For each clip provide:
1. clip_title: Attention-grabbing title
2. hook: First 3 seconds (must stop scrollers)
3. script: Full clip script (<30 seconds when spoken)
4. hashtags: 5-7 relevant hashtags

Return as JSON array with keys: clip_title, hook, script, hashtags
Return ONLY the JSON array."""
    
    try:
        response = await generate_with_llm(system_message, user_message)
        
        json_str = response.strip()
        if json_str.startswith("```"):
            json_str = json_str.split("```")[1]
            if json_str.startswith("json"):
                json_str = json_str[4:]
        
        clips_data = json.loads(json_str)
        
        clips = []
        for c in clips_data:
            clip = ViralClip(
                episode_id=req.episode_id,
                clip_title=c["clip_title"],
                hook=c["hook"],
                script=c["script"],
                hashtags=c.get("hashtags", [])
            )
            doc = clip.model_dump()
            doc["created_at"] = doc["created_at"].isoformat()
            await db.clips.insert_one(doc)
            clips.append(clip.model_dump())
        
        return {"clips": clips}
        
    except Exception as e:
        logger.error(f"Clip extraction error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/clips")
async def list_clips(episode_id: Optional[str] = None, limit: int = 50):
    """List clips"""
    query = {}
    if episode_id:
        query["episode_id"] = episode_id
    
    clips = await db.clips.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return {"clips": clips}

@api_router.post("/premium/generate")
async def generate_premium_content(req: PremiumGenerateRequest, request: Request):
    """Generate premium deep-dive content"""
    episode = await db.episodes.find_one({"episode_id": req.episode_id}, {"_id": 0})
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")
    
    system_message = """You are creating exclusive premium content for THE WALL STREET INTELLIGENCE subscribers.
    This is high-value, insider-level material that goes far beyond the free episode.
    Include step-by-step frameworks, hidden insights, and actionable strategies.
    Content should be worth paying for - make subscribers feel they have an unfair advantage."""
    
    user_message = f"""Create premium deep-dive content based on this episode:

Title: {episode['title']}
Script excerpt: {episode['full_script'][:3000]}

Generate:
1. title: Premium content title
2. deep_dive: 1000+ word comprehensive analysis with insider insights
3. frameworks: 3-5 step-by-step actionable frameworks
4. insights: 5-7 hidden insights not covered in the free episode

Return as JSON with keys: title, deep_dive, frameworks (array), insights (array)
Return ONLY the JSON."""
    
    try:
        response = await generate_with_llm(system_message, user_message)
        
        json_str = response.strip()
        if json_str.startswith("```"):
            json_str = json_str.split("```")[1]
            if json_str.startswith("json"):
                json_str = json_str[4:]
        
        premium_data = json.loads(json_str)
        
        premium = PremiumContent(
            episode_id=req.episode_id,
            title=premium_data["title"],
            deep_dive=premium_data["deep_dive"],
            frameworks=premium_data.get("frameworks", []),
            insights=premium_data.get("insights", [])
        )
        
        doc = premium.model_dump()
        doc["created_at"] = doc["created_at"].isoformat()
        await db.premium_content.insert_one(doc)
        
        return premium.model_dump()
        
    except Exception as e:
        logger.error(f"Premium content generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/premium")
async def list_premium_content(episode_id: Optional[str] = None, limit: int = 20):
    """List premium content"""
    query = {}
    if episode_id:
        query["episode_id"] = episode_id
    
    content = await db.premium_content.find(query, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return {"content": content}

# ============== TTS / VOICE GENERATION ==============

@api_router.post("/tts/generate")
async def generate_tts(req: TTSGenerateRequest, request: Request):
    """Generate text-to-speech audio using ElevenLabs"""
    from elevenlabs import ElevenLabs, VoiceSettings
    
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        raise HTTPException(status_code=400, detail="ElevenLabs API key not configured. Please add ELEVENLABS_API_KEY to backend environment.")
    
    try:
        eleven_client = ElevenLabs(api_key=api_key)
        
        voice_settings = VoiceSettings(
            stability=req.stability,
            similarity_boost=req.similarity_boost
        )
        
        audio_generator = eleven_client.text_to_speech.convert(
            text=req.text,
            voice_id=req.voice_id,
            model_id="eleven_multilingual_v2",
            voice_settings=voice_settings
        )
        
        audio_data = b""
        for chunk in audio_generator:
            audio_data += chunk
        
        audio_b64 = base64.b64encode(audio_data).decode()
        
        return {
            "audio_url": f"data:audio/mpeg;base64,{audio_b64}",
            "text": req.text[:100] + "..." if len(req.text) > 100 else req.text,
            "voice_id": req.voice_id
        }
        
    except Exception as e:
        logger.error(f"TTS generation error: {e}")
        raise HTTPException(status_code=500, detail=f"TTS generation failed: {str(e)}")

@api_router.get("/voices")
async def list_voices():
    """List available ElevenLabs voices"""
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        # Return preset voices when API key not available
        return {
            "voices": [
                {"voice_id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel (Female)", "description": "Calm, strategic"},
                {"voice_id": "EXAVITQu4vr4xnSDxMaL", "name": "Bella (Female)", "description": "Sharp, provocative"},
                {"voice_id": "pNInz6obpgDQGcFmaJgB", "name": "Adam (Male)", "description": "Deep, authoritative"},
                {"voice_id": "yoZ06aMxZJJ28mfd3POQ", "name": "Sam (Male)", "description": "Professional narrator"}
            ],
            "note": "ElevenLabs API key not configured - showing preset voices"
        }
    
    try:
        from elevenlabs import ElevenLabs
        eleven_client = ElevenLabs(api_key=api_key)
        voices_response = eleven_client.voices.get_all()
        
        voices = []
        for voice in voices_response.voices:
            voices.append({
                "voice_id": voice.voice_id,
                "name": voice.name,
                "description": voice.description or ""
            })
        
        return {"voices": voices}
        
    except Exception as e:
        logger.error(f"Error fetching voices: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# ============== PUBLISHING MANAGEMENT ==============

class PublishRequest(BaseModel):
    episode_id: str
    platforms: List[str]

@api_router.post("/publish")
async def publish_episode(req: PublishRequest, request: Request):
    """Queue episode for publishing to platforms"""
    episode = await db.episodes.find_one({"episode_id": req.episode_id}, {"_id": 0})
    if not episode:
        raise HTTPException(status_code=404, detail="Episode not found")
    
    publish_record = {
        "publish_id": str(uuid.uuid4()),
        "episode_id": req.episode_id,
        "platforms": req.platforms,
        "status": "queued",
        "results": {},
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.publish_queue.insert_one(publish_record)
    
    # Update episode status
    await db.episodes.update_one(
        {"episode_id": req.episode_id},
        {"$set": {"status": "publishing", "publish_platforms": req.platforms}}
    )
    
    return {
        "message": "Episode queued for publishing",
        "publish_id": publish_record["publish_id"],
        "platforms": req.platforms,
        "note": "Publishing automation requires platform API credentials (Spotify, YouTube, etc.)"
    }

@api_router.get("/publish/queue")
async def get_publish_queue(limit: int = 20):
    """Get publishing queue"""
    queue = await db.publish_queue.find({}, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(limit)
    return {"queue": queue}

# ============== ANALYTICS ==============

@api_router.get("/analytics/overview")
async def get_analytics_overview():
    """Get analytics overview"""
    total_episodes = await db.episodes.count_documents({})
    total_topics = await db.topics.count_documents({})
    total_clips = await db.clips.count_documents({})
    total_premium = await db.premium_content.count_documents({})
    
    recent_episodes = await db.episodes.find({}, {"_id": 0, "episode_id": 1, "title": 1, "status": 1, "created_at": 1}).sort("created_at", -1).limit(5).to_list(5)
    
    return {
        "totals": {
            "episodes": total_episodes,
            "topics": total_topics,
            "clips": total_clips,
            "premium_content": total_premium
        },
        "recent_episodes": recent_episodes,
        "engagement": {
            "note": "Connect analytics platforms (Spotify, YouTube) for real engagement data"
        }
    }

# ============== PAYMENTS (STRIPE) ==============
import stripe

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY") or "sk_test_emergent"
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
TAX_MODE = "full"

PLANS = {
    "insider_monthly": {"tier": "insider", "name": "WSI Insider", "interval": "month", "amount": 19.0},
    "insider_yearly": {"tier": "insider", "name": "WSI Insider", "interval": "year", "amount": 190.0},
    "inner_circle_monthly": {"tier": "inner_circle", "name": "WSI Inner Circle", "interval": "month", "amount": 49.0},
    "inner_circle_yearly": {"tier": "inner_circle", "name": "WSI Inner Circle", "interval": "year", "amount": 490.0},
}

class CheckoutRequest(BaseModel):
    lookup_key: str
    origin_url: str

def _mark_paid(s) -> dict:
    return {"status": "completed", "payment_status": "paid",
            "stripe_subscription_id": s.get("subscription"),
            "stripe_payment_intent_id": s.get("payment_intent"),
            "updated_at": datetime.now(timezone.utc).isoformat()}

@api_router.get("/payments/plans")
async def list_plans():
    return [{"lookup_key": k, **v} for k, v in PLANS.items()]

@api_router.post("/payments/checkout")
async def create_checkout(req: CheckoutRequest, user: User = Depends(require_auth)):
    if req.lookup_key not in PLANS:
        raise HTTPException(400, "Unknown plan")
    if await db.payment_transactions.find_one({"user_id": user.user_id, "payment_status": "paid"}):
        raise HTTPException(409, "You already have an active membership")
    prices = stripe.Price.list(lookup_keys=[req.lookup_key], active=True, limit=1).data
    if not prices:
        raise HTTPException(500, f"Price not found: {req.lookup_key}")
    price = prices[0]
    kwargs = dict(
        line_items=[{"price": price.id, "quantity": 1}],
        mode="subscription" if price.recurring else "payment",
        success_url=f"{req.origin_url}/payment/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{req.origin_url}/payment/cancel",
        customer_email=user.email,
        metadata={"user_id": user.user_id, "lookup_key": req.lookup_key},
    )
    try:
        session = stripe.checkout.Session.create(**kwargs, managed_payments={"enabled": True})
    except stripe.error.InvalidRequestError as e:
        msg = (e.user_message or str(e)).lower()
        if "managed payments" in msg or "ineligible" in msg or "managed_payments" in msg:
            session = stripe.checkout.Session.create(
                **kwargs, automatic_tax={"enabled": True}, billing_address_collection="required")
        else:
            raise
    now = datetime.now(timezone.utc).isoformat()
    await db.payment_transactions.insert_one({
        "session_id": session.id, "user_id": user.user_id, "email": user.email,
        "lookup_key": req.lookup_key, "tier": PLANS[req.lookup_key]["tier"],
        "amount": float((price.unit_amount or 0) / 100), "currency": price.currency,
        "status": "initiated", "payment_status": "pending", "created_at": now, "updated_at": now,
    })
    return {"checkout_url": session.url, "session_id": session.id}

@api_router.get("/payments/status/{session_id}")
async def payment_status(session_id: str):
    record = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
    if not record:
        raise HTTPException(404, "Transaction not found")
    if record.get("payment_status") != "paid":
        try:
            s = stripe.checkout.Session.retrieve(session_id)
            if s.payment_status == "paid" or s.status == "complete":
                await db.payment_transactions.update_one(
                    {"session_id": session_id, "payment_status": {"$ne": "paid"}},
                    {"$set": _mark_paid(s)})
                record = await db.payment_transactions.find_one({"session_id": session_id}, {"_id": 0})
            elif s.status == "expired":
                await db.payment_transactions.update_one(
                    {"session_id": session_id}, {"$set": {"status": "expired", "payment_status": "expired"}})
                record["status"], record["payment_status"] = "expired", "expired"
        except stripe.error.StripeError:
            pass
    return {"session_id": record["session_id"], "status": record["status"],
            "payment_status": record["payment_status"]}

@api_router.get("/payments/membership")
async def my_membership(user: User = Depends(require_auth)):
    record = await db.payment_transactions.find_one(
        {"user_id": user.user_id, "payment_status": "paid"}, {"_id": 0},
        sort=[("updated_at", -1)])
    if not record:
        return {"active": False, "tier": None}
    plan = PLANS.get(record["lookup_key"], {})
    return {"active": True, "tier": record["tier"], "plan_name": plan.get("name"),
            "interval": plan.get("interval"), "amount": record["amount"],
            "since": record["updated_at"]}

@api_router.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig, STRIPE_WEBHOOK_SECRET)
    except (stripe.error.SignatureVerificationError, ValueError):
        raise HTTPException(400, "Invalid signature")
    obj, t = event["data"]["object"], event["type"]
    now = datetime.now(timezone.utc).isoformat()
    if t == "checkout.session.completed":
        await db.payment_transactions.update_one(
            {"session_id": obj["id"], "payment_status": {"$ne": "paid"}},
            {"$set": {**_mark_paid(obj), "payment_status": obj.get("payment_status", "paid")}})
    elif t == "checkout.session.async_payment_succeeded":
        await db.payment_transactions.update_one({"session_id": obj["id"]},
            {"$set": {"payment_status": "paid", "updated_at": now}})
    elif t == "checkout.session.async_payment_failed":
        await db.payment_transactions.update_one({"session_id": obj["id"]},
            {"$set": {"status": "failed", "payment_status": "failed", "updated_at": now}})
    elif t == "checkout.session.expired":
        await db.payment_transactions.update_one({"session_id": obj["id"]},
            {"$set": {"status": "expired", "payment_status": "expired", "updated_at": now}})
    elif t == "customer.subscription.deleted":
        await db.payment_transactions.update_many({"stripe_subscription_id": obj.get("id")},
            {"$set": {"status": "canceled", "payment_status": "canceled", "updated_at": now}})
    elif t == "charge.refunded":
        await db.payment_transactions.update_one({"stripe_payment_intent_id": obj.get("payment_intent")},
            {"$set": {"status": "refunded", "payment_status": "refunded", "updated_at": now}})
    return {"status": "ok"}

# ============== HEALTH CHECK ==============

@api_router.get("/")
async def root():
    return {"message": "THE WALL STREET INTELLIGENCE API", "status": "operational"}

@api_router.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
