"""Sanabil assistant: a small help chatbot that explains where things are on the website.

Two versions: the office assistant (admins, dispatchers) and the field assistant (farmers, combine operators).
The browser never sees the AI key: it calls /api/assistant/chat, and this server calls the AI service.

Settings (environment or .env):
    ANTHROPIC_API_KEY          use Claude (default model claude-haiku-5-5)
    OPENAI_API_KEY             or any OpenAI-compatible service (OpenAI, Gemini, Groq, ...)
    OPENAI_BASE_URL            default https://api.openai.com/v1
    SANABIL_AI_MODEL           override the model name
No key: the assistant answers 503 ASSISTANT_OFF and the website shows that it is not configured.
"""
import json
import os
import time
from collections import defaultdict, deque

import httpx
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..core import ADMIN_ROLES, ApiError, current_user
from ..models import User

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

MAX_TURNS, MAX_CHARS, MAX_TOKENS, PER_HOUR = 6, 600, 400, 20
_calls: dict[str, deque] = defaultdict(deque)

COMMON = """You are the help assistant of Sanabil, a website that plans Algeria's grain harvest (wilaya of Setif demo):
it estimates when each field is ripe, plans which combine harvester goes to which field and when, and gives each
truckload a time slot at a collection centre, so less grain is lost in the field.

RULES
- Only answer questions about using this website, the harvest planning it does, and the user's own steps on it.
- If the question is about anything else (politics, general chat, homework, code, other websites, medical, prices of
  things outside the site...), answer with one short polite sentence that you can only help with Sanabil, and stop.
- Never invent screens, buttons or features. If the guide below does not cover it, say so and suggest the
  Contacts page (harvest office phone and email).
- Answer in the user's language ({lang_name}). Be brief: at most 5 short lines or 5 steps. Name buttons exactly as
  they appear in that language when you know it, otherwise as in the guide.
- You cannot see or change the user's data; tell them where to look or what to press.
- The user is now on the screen: {screen}.
"""

FIELD_GUIDE = """VERSION: field assistant (farmers and combine operators). The user is a {role}.

FARMER SCREENS (top bar)
- My fields: list of the farmer's fields. "Register a field" form at the bottom: name, crop (durum wheat, soft wheat,
  barley, triticale, oats), variety (optional), sowing date (mandatory, otherwise refused), area in ha, irrigated,
  longitude/latitude. Registration before 31 March gives the harvest-date promise.
  Buttons per field: Forecast (estimated ripe window, most likely ripe day, expected yield and tonnes, grain lost per
  day of waiting, harvestable days, next 7 days of weather), Request harvest, Delete.
- Request harvest: optional "My field is ready from" date and notes, then Send request. If the date is more than
  3 days earlier than Sanabil's estimate, a proof is asked: a GPS video or photo filmed in the field (sent within 48 h,
  refused if the GPS points are not on the field), a specialist report, or "Ask for a visit". Proof deadline: 3 days.
  After 2 rejected proofs only a visit is accepted.
- My requests: each request with status, our estimate, your date, proof status, ripe date used, harvest slot
  (day, time, combine), collection centre, and who to call (combine operator phone, centre phone). Proof panel:
  Start GPS, film the crop about 30 s, Send proof. Cancel a request there too.
- Notifications: the first harvest slot, any change (marked urgent when it is within 2 days or moves earlier),
  removal from the plan, proof accepted/rejected/expired. "Mark read" / "Mark all read".
- Contacts: harvest office (phone, WhatsApp, email, address, hours) and every collection centre.
- Profile: name and language (Arabic, French, English). The language switch (ع / FR / EN) is also in the top bar.

PROMISE
- Small farms (10 ha or less) registered before 31 March: harvested within 5 days of being ripe; others within 10.
- The ripe date is an estimate; plans are adjusted as the season goes, with as few changes as possible, and the
  farmer is notified of every change.

COMBINE OPERATOR SCREENS
- My jobs: the day's fields in order with start/end, travel time; "Previous day / Today / Next day"; mark each job
  started or done, or report an issue.
- Report breakdown: expected repair hours and a note; the published plan is re-planned automatically.
"""

OFFICE_GUIDE = """VERSION: office assistant (harvest office admins and dispatchers). The user is a {role}.

The office home is the WHEAT MENU: each grain opens a section. Inside a section, "Wheat menu" (top left) or the
small wheat in the bottom corner goes back. Profile and Log out are top right, with the language switch.

SECTIONS
- Plans: "Run a plan" with mode optimized (about 2-3 minutes, page refreshes itself) or baseline (first come first
  served, seconds), optional solver seconds and date range. "Re-plan the published plan now" keeps tomorrow fixed and
  changes as few slots as possible. Plans table: missed promise, grain lost (t), road km, centre queue (h), changes.
  Per plan: View (Scorecard, Combine timetable, Field assignments, Combine positions, Centre slots, What changed),
  Publish (farmers get notified only if their slot is new or changed; operators get their work plan).
- Proofs: farmers whose claimed date is much earlier than the estimate send a GPS video/photo (checked automatically:
  on the field, recent), a specialist report, or ask for a visit. View file, then Accept (sets "ripe from") or Reject
  (optional reason). Accepting replaces the estimate in the next plans. About 10% of accepted videos get a spot-check visit.
- Simulator: replays the season against a hidden truth (true ripe days differ from the estimate). Policy optimized or
  baseline, real queue on/off, seed (same seed to compare). Replay animation and "Compare two simulations".
- Requests: all harvest requests with filters (status, crop, submitted from/to) and pages.
- Fleet: combines, trucks, centres, users: "+ New" opens a short form (click on the small map to place it), Edit, Delete.
  Centre contacts are edited here.
- Registrations: every farmer's registration form (farmers register their fields themselves): farmer, phone, field,
  crop, area, sowing date, location on a map, whether it has the harvest-date promise (registered before 31 March) and
  the harvest request status. Search by name, phone, field or commune; filter by crop or promise; "View form".
- Events: "What happened?" storm or heavy rain (day too wet to harvest), a combine broke down (out for its repair
  days), a combine is repaired, a collection centre is closed. Each event starts a re-plan of the published plan automatically; review "What changed", then publish.
- Live map: last reported positions of combines and centres. Refresh.
- Settings: demo datasets (one per wilaya, "Load") and plain questions grouped by topic: harvest promise days,
  working day, proofs, re-planning, grain price and planning time. "Save changes".
- Contacts: office contacts (editable here) and centres; shown to everyone, also on the landing page.
- Notifications: proofs to review, visits requested.

PLANNING LOGIC (to explain results)
- Order of goals: 1) keep the promise (small farms within 5 days of ripe, others 10), 2) lose the least grain,
  3) drive the fewest km. Each goal is optimized, then locked before the next.
- Centre slots: each 10 t truckload gets a centre and an unloading time; enough trucks are assumed.
"""

LANG_NAMES = {"ar": "Arabic", "fr": "French", "en": "English"}


class Msg(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=4000)


class ChatIn(BaseModel):
    messages: list[Msg] = Field(min_length=1, max_length=40)
    screen: str | None = Field(default=None, max_length=60)
    lang: str | None = Field(default=None, max_length=5)


def _provider() -> tuple[str, str, str] | None:
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic", os.environ["ANTHROPIC_API_KEY"], os.getenv("SANABIL_AI_MODEL") or "claude-haiku-5-5"
    if os.getenv("OPENAI_API_KEY"):
        return "openai", os.environ["OPENAI_API_KEY"], os.getenv("SANABIL_AI_MODEL") or "gpt-4o-mini"
    return None


def version_for(user: User) -> str:
    return "office" if user.role in ADMIN_ROLES else "field"


def system_prompt(user: User, screen: str | None, lang: str) -> str:
    guide = OFFICE_GUIDE if version_for(user) == "office" else FIELD_GUIDE
    return (COMMON.format(lang_name=LANG_NAMES.get(lang, "English"), screen=screen or "the main page")
            + "\n" + guide.format(role=user.role))


@router.get("/status")
def status(user: User = Depends(current_user)):
    p = _provider()
    return {"enabled": p is not None, "provider": p[0] if p else None, "version": version_for(user),
            "limit_per_hour": PER_HOUR}


def _rate_limit(user_id: str) -> None:
    now, q = time.time(), _calls[user_id]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= PER_HOUR:
        raise ApiError(429, "ASSISTANT_LIMIT", f"At most {PER_HOUR} questions per hour", {"retry_after_s": int(3600 - (now - q[0]))})
    q.append(now)


def _stream_anthropic(key: str, model: str, system: str, msgs: list[dict]):
    body = {"model": model, "max_tokens": MAX_TOKENS, "system": system, "messages": msgs, "stream": True}
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    with httpx.stream("POST", "https://api.anthropic.com/v1/messages", json=body, headers=headers, timeout=30) as r:
        if r.status_code != 200:
            yield f"[assistant error {r.status_code}]"
            return
        for line in r.iter_lines():
            if line.startswith("data:"):
                ev = json.loads(line[5:].strip() or "{}")
                if ev.get("type") == "content_block_delta":
                    yield ev.get("delta", {}).get("text", "")


def _stream_openai(key: str, model: str, system: str, msgs: list[dict]):
    base = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    body = {"model": model, "max_tokens": MAX_TOKENS, "stream": True, "messages": [{"role": "system", "content": system}] + msgs}
    with httpx.stream("POST", f"{base}/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"}, timeout=30) as r:
        if r.status_code != 200:
            yield f"[assistant error {r.status_code}]"
            return
        for line in r.iter_lines():
            data = line[5:].strip() if line.startswith("data:") else ""
            if data and data != "[DONE]":
                yield (json.loads(data).get("choices") or [{}])[0].get("delta", {}).get("content") or ""


@router.post("/chat")
def chat(body: ChatIn, user: User = Depends(current_user)):
    p = _provider()
    if p is None:
        raise ApiError(503, "ASSISTANT_OFF", "The assistant is not configured (no AI key on the server)")
    _rate_limit(user.id)
    msgs = [{"role": m.role, "content": m.content[:MAX_CHARS]} for m in body.messages[-MAX_TURNS:]]
    while msgs and msgs[0]["role"] != "user":          # the conversation must start with the user
        msgs.pop(0)
    if not msgs or msgs[-1]["role"] != "user":
        raise ApiError(422, "LAST_MESSAGE_NOT_USER", "The last message must be the user's question")
    lang = body.lang if body.lang in LANG_NAMES else (user.lang if user.lang in LANG_NAMES else "en")
    system = system_prompt(user, body.screen, lang)
    kind, key, model = p
    gen = _stream_anthropic if kind == "anthropic" else _stream_openai

    def run():
        try:
            yield from gen(key, model, system, msgs)
        except httpx.HTTPError:
            yield "[assistant unreachable]"
    return StreamingResponse(run(), media_type="text/plain; charset=utf-8", headers={"Cache-Control": "no-store"})
