"""Wall Street Terminal Institute (WSTI): course catalog, per-course checkout, lessons, quizzes and an AI course builder with admin approval."""
import asyncio
import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

import httpx
import stripe
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field

from server import api_router, db, User, require_auth, require_admin, get_current_user, is_admin, public_base, _parse_llm_json
import institute_content as content

logger = logging.getLogger(__name__)
DRAFT = "Draft — not yet approved for publication"
PUBLIC_Q = ("id", "objective", "topic", "difficulty", "question", "options")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def seed():
    for c in content.COURSES:
        await db.wsti_courses.update_one({"course_id": c["course_id"]}, {"$setOnInsert": {**c, "modules": [], "created_at": _now()}}, upsert=True)
    await db.wsti_courses.update_one({"course_id": "WSTI-SIE", "modules": []}, {"$set": {"modules": content.SIE_MODULES}})
    await db.wsti_lessons.update_one({"lesson_id": content.SIE_L1["lesson_id"]}, {"$setOnInsert": {**content.SIE_L1, "status": "draft", "created_by": "WSTI seed",
                                                                                                   "created_at": _now()}}, upsert=True)
    await db.wsti_lessons.create_index("lesson_id", unique=True)
    await db.wsti_enrollments.create_index([("user_id", 1), ("course_id", 1)], unique=True)


async def courses() -> list:
    return await db.wsti_courses.find({}, {"_id": 0}).sort([("launch_phase", 1), ("course_id", 1)]).to_list(100)


async def _enrolled(user: Optional[User], course_id: str) -> bool:
    return bool(user and await db.wsti_enrollments.find_one({"user_id": user.user_id, "course_id": course_id, "status": "active"}))


@api_router.get("/institute/catalog")
async def institute_catalog():
    items = await courses()
    counts = {d["_id"]: d["n"] async for d in db.wsti_lessons.aggregate([{"$match": {"status": "approved"}}, {"$group": {"_id": "$course_id", "n": {"$sum": 1}}}])}
    for c in items:
        c["published_lessons"] = counts.get(c["course_id"], 0)
        c.pop("modules", None)
        c.pop("published_by", None)
    return {"courses": items, "routes": content.ROUTES, "launch_plan": content.LAUNCH_PLAN, "proposed_additions": content.PROPOSED, "intro": content.HOMEPAGE_INTRO,
            "groups": [content.A, content.B, content.C]}


@api_router.get("/institute/courses/{course_id}")
async def institute_course(course_id: str, user: Optional[User] = Depends(get_current_user)):
    c = await db.wsti_courses.find_one({"course_id": course_id}, {"_id": 0})
    if not c:
        raise HTTPException(404, "Course not found")
    admin = bool(user and is_admin(user))
    q = {"course_id": course_id} if admin else {"course_id": course_id, "status": "approved"}
    lessons = await db.wsti_lessons.find(q, {"_id": 0, "lesson_id": 1, "module_id": 1, "order": 1, "title": 1, "est_min": 1, "status": 1}).sort([("module_id", 1), ("order", 1)]).to_list(500)
    enrolled = await _enrolled(user, course_id)
    preview = next((x["lesson_id"] for x in lessons if x["status"] == "approved"), None)
    for x in lessons:
        x["locked"] = not (admin or enrolled or x["lesson_id"] == preview)
    jobs = await db.wsti_jobs.find({"course_id": course_id}, {"_id": 0}).sort("created_at", -1).to_list(10) if admin else []
    if not admin:
        c.pop("published_by", None)
    waitlist = await db.wsti_notify.count_documents({"course_id": course_id}) if admin else None
    return {**c, "lessons": lessons, "enrolled": enrolled, "is_admin": admin, "preview_lesson": preview, "jobs": jobs, "waitlist": waitlist,
            "offer": None if enrolled else await launch_offer(user, c)}


async def _lesson_for(lesson_id: str, user: Optional[User]) -> tuple:
    les = await db.wsti_lessons.find_one({"lesson_id": lesson_id}, {"_id": 0})
    if not les:
        raise HTTPException(404, "Lesson not found")
    admin = bool(user and is_admin(user))
    if not admin:
        if les["status"] != "approved":
            raise HTTPException(404, "Lesson not found")
        first = await db.wsti_lessons.find_one({"course_id": les["course_id"], "status": "approved"}, {"lesson_id": 1}, sort=[("module_id", 1), ("order", 1)])
        if first["lesson_id"] != lesson_id and not await _enrolled(user, les["course_id"]):
            raise HTTPException(403, "Enroll in this course to open the lesson")
    return les, admin


@api_router.get("/institute/lessons/{lesson_id}")
async def institute_lesson(lesson_id: str, user: Optional[User] = Depends(get_current_user)):
    les, admin = await _lesson_for(lesson_id, user)
    out = {k: v for k, v in les.items() if k not in ("instructor_md", "questions")}
    out["questions"] = [{k: q.get(k) for k in PUBLIC_Q} for q in les.get("questions", [])]
    if admin:
        out["instructor_md"], out["answer_key"] = les.get("instructor_md"), les.get("questions", [])
    if les["status"] != "approved":
        out["draft_notice"] = DRAFT
    return out


RETRY_MIN = 10


class Answers(BaseModel):
    answers: dict[str, str]


@api_router.post("/institute/lessons/{lesson_id}/check")
async def institute_check(lesson_id: str, req: Answers, user: Optional[User] = Depends(get_current_user)):
    les, _ = await _lesson_for(lesson_id, user)
    qs = les.get("questions", [])
    if not qs or any(not req.answers.get(q["id"]) for q in qs):
        raise HTTPException(422, "Answer every question before checking — answers are revealed after you submit")
    results = []
    for q in les.get("questions", []):
        picked = req.answers.get(q["id"])
        results.append({"id": q["id"], "picked": picked, "correct": q["answer"], "is_correct": picked == q["answer"], "explanation": q["explanation"],
                        "why_wrong": (q.get("distractors") or {}).get(picked) if picked and picked != q["answer"] else None, "remediation": q.get("remediation")})
    score = sum(r["is_correct"] for r in results)
    counts = True
    if user:
        recent = await db.wsti_attempts.find_one({"user_id": user.user_id, "lesson_id": lesson_id}, sort=[("at", -1)])
        counts = not (recent and datetime.now(timezone.utc) - datetime.fromisoformat(recent["at"]) < timedelta(minutes=RETRY_MIN))
        await db.wsti_attempts.insert_one({"user_id": user.user_id, "lesson_id": lesson_id, "course_id": les["course_id"], "score": score, "total": len(results),
                                           "counts": counts, "at": _now()})
    return {"score": score, "total": len(results), "results": results, "counts_for_certificate": counts, "retry_minutes": RETRY_MIN,
            "note": "WSTI practice scores show readiness by topic only; they do not predict an official exam result."}


OFFER_USD, OFFER_HOURS = 50, 48


async def launch_offer(user: Optional[User], c: dict) -> Optional[dict]:
    if not (user and c.get("published_at") and c.get("price_usd")):
        return None
    ends = datetime.fromisoformat(c["published_at"]) + timedelta(hours=OFFER_HOURS)
    if datetime.now(timezone.utc) >= ends or not await db.wsti_notify.find_one({"course_id": c["course_id"], "email": user.email.lower(), "confirmed": {"$ne": False}}):
        return None
    return {"off_usd": OFFER_USD, "price_usd": round(max(c["price_usd"] - OFFER_USD, 1), 2), "ends_at": ends.isoformat()}


@api_router.post("/institute/courses/{course_id}/checkout")
async def institute_checkout(course_id: str, request: Request, user: User = Depends(require_auth)):
    c = await db.wsti_courses.find_one({"course_id": course_id}, {"_id": 0, "course_id": 1, "title": 1, "price_usd": 1, "published": 1, "published_at": 1})
    if not c or not c.get("price_usd") or not c.get("published"):
        raise HTTPException(400, "This course is not on sale yet")
    if await _enrolled(user, course_id):
        raise HTTPException(409, "You are already enrolled")
    base = public_base(request)
    offer = await launch_offer(user, c)
    amount = int(round((offer["price_usd"] if offer else c["price_usd"]) * 100))
    s = await asyncio.to_thread(lambda: stripe.checkout.Session.create(
        mode="payment", customer_email=user.email,
        line_items=[{"price_data": {"currency": "usd", "unit_amount": amount, "product_data": {"name": f"WSTI · {c['title']} (online course)"}}, "quantity": 1}],
        success_url=f"{base}/institute/course/{course_id}?wsti_session={{CHECKOUT_SESSION_ID}}", cancel_url=f"{base}/institute/course/{course_id}",
        metadata={"kind": "wsti_course", "course_id": course_id, "user_id": user.user_id}))
    await db.wsti_payments.insert_one({"session_id": s.id, "course_id": course_id, "user_id": user.user_id, "email": user.email, "amount": amount / 100,
                                       "launch_offer": bool(offer), "status": "pending_payment", "created_at": _now()})
    return {"checkout_url": s.url}


async def confirm_payment(session_id: str) -> Optional[dict]:
    s = await asyncio.to_thread(stripe.checkout.Session.retrieve, session_id)
    if s.payment_status != "paid":
        return None
    pay = await db.wsti_payments.find_one_and_update({"session_id": session_id, "status": "pending_payment"},
                                                     {"$set": {"status": "paid", "paid_at": _now(), "payment_intent": s.payment_intent}})
    if pay:
        await db.wsti_enrollments.update_one({"user_id": pay["user_id"], "course_id": pay["course_id"]},
                                             {"$set": {"status": "active", "session_id": session_id, "enrolled_at": _now(), "email": pay["email"]}}, upsert=True)
        import team_sheet
        c = await db.wsti_courses.find_one({"course_id": pay["course_id"]}, {"_id": 0, "title": 1})
        u = await db.users.find_one({"user_id": pay["user_id"]}, {"_id": 0, "name": 1})
        team_sheet.course_sale(pay, (c or {}).get("title", pay["course_id"]), (u or {}).get("name", ""))
    return await db.wsti_payments.find_one({"session_id": session_id}, {"_id": 0})


@api_router.get("/institute/status/{session_id}")
async def institute_status(session_id: str, user: User = Depends(require_auth)):
    if not await db.wsti_payments.find_one({"session_id": session_id, "user_id": user.user_id}):
        raise HTTPException(404, "Payment not found")
    p = await confirm_payment(session_id)
    return {"status": (p or {}).get("status", "pending_payment")}


@api_router.get("/institute/mine")
async def institute_mine(user: User = Depends(require_auth)):
    return {"course_ids": [e["course_id"] async for e in db.wsti_enrollments.find({"user_id": user.user_id, "status": "active"}, {"course_id": 1})]}


class CourseEdit(BaseModel):
    price_usd: Optional[float] = Field(None, ge=0, le=100000)


@api_router.put("/institute/admin/courses/{course_id}")
async def admin_course(course_id: str, req: CourseEdit, user: User = Depends(require_admin)):
    res = await db.wsti_courses.update_one({"course_id": course_id}, {"$set": {"price_usd": req.price_usd or None}})
    if not res.matched_count:
        raise HTTPException(404, "Course not found")
    return {"price_usd": req.price_usd or None}


class LessonEdit(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    student_md: str = Field(min_length=50, max_length=120000)
    instructor_md: str = Field("", max_length=60000)


@api_router.put("/institute/admin/lessons/{lesson_id}")
async def admin_edit_lesson(lesson_id: str, req: LessonEdit, user: User = Depends(require_admin)):
    res = await db.wsti_lessons.update_one({"lesson_id": lesson_id}, {"$set": {**req.model_dump(), "status": "draft", "edited_by": user.email, "edited_at": _now()}})
    if not res.matched_count:
        raise HTTPException(404, "Lesson not found")
    return {"ok": True, "status": "draft"}


@api_router.post("/institute/admin/lessons/{lesson_id}/{action}")
async def admin_review_lesson(lesson_id: str, action: Literal["approve", "unpublish"], user: User = Depends(require_admin)):
    les = await db.wsti_lessons.find_one({"lesson_id": lesson_id}, {"student_md": 1})
    if not les:
        raise HTTPException(404, "Lesson not found")
    old, new = (f"**Status:** {DRAFT}", "**Status:** Reviewed and approved") if action == "approve" else ("**Status:** Reviewed and approved", f"**Status:** {DRAFT}")
    upd = {"status": "approved", "approved_by": user.email, "approved_at": _now()} if action == "approve" else {"status": "draft"}
    await db.wsti_lessons.update_one({"lesson_id": lesson_id}, {"$set": {**upd, "student_md": les["student_md"].replace(old, new)},
                                                                **({} if action == "approve" else {"$unset": {"approved_by": "", "approved_at": ""}})})
    return {"ok": True, **upd}


@api_router.delete("/institute/admin/lessons/{lesson_id}")
async def admin_delete_lesson(lesson_id: str, user: User = Depends(require_admin)):
    await db.wsti_lessons.delete_one({"lesson_id": lesson_id, "status": "draft"})
    return {"ok": True}


# ---------- AI course builder ----------
MASTER = """You are WSTI's curriculum director, financial educator and assessment designer for Wall Street Terminal Institute (WallStreetTerminal.tv).
Write original, practical lessons in clear English for U.S. learners. Define jargon the first time it appears. Teach students how to answer exam questions,
perform realistic financial tasks and explain their decisions. Never reproduce secure exam questions, proprietary textbooks or provider question banks.
Use fictional data or clearly labelled, dated data; never invent live quotes or platform features. Do not imply regulatory endorsement, guaranteed results,
a license, a designation or a job. Label WSTI estimates as estimates. If a fact cannot be verified from the official source text provided, write "Needs verification"
instead of stating it. Show calculation steps, units and rounding rules."""

LESSON_SPEC = """Write ONE complete lesson. Return ONLY JSON:
{"title": str, "est_min": int,
 "student_md": Markdown with these sections in order: '# <lesson_id> · <title>', a line '**Estimated time:** N minutes (WSTI estimate) · **Module:** ... · **Status:** Draft — not yet approved for publication',
   **Objective**, ## Opening scenario, ## Teaching text (complete, not an outline), ## Worked example (table with steps, units, rounding), ## Common mistake, ## Guided exercise,
   ## Independent task, ## Recap, ## Worksheet (table), ## Video script (timestamps), ## Slide-by-slide visual directions, ## Transcript, ## Accessible chart description,
   ## Career application (job task, interview question, portfolio artifact). Do NOT include answers in student_md.
 "instructor_md": Markdown answer keys for the guided exercise, independent task, worksheet and interview question, plus review notes listing anything that needs verification,
 "questions": exactly 5 original multiple-choice items: [{"id": "<lesson_id>-Q1", "objective", "topic", "difficulty": "easy|medium|hard", "question",
   "options": {"A","B","C","D"}, "answer": "A|B|C|D", "explanation", "distractors": {letter: why wrong for each wrong option}, "source", "remediation"}]}"""

SYLLABUS_SPEC = """Design the syllabus. Return ONLY JSON: {"modules": [{"module_id": "<CODE>-M1", "title", "official_topic": official outline section (with weight if verified, else 'Needs verification'),
"outcomes": [measurable outcomes], "lessons": [{"lesson_id": "<CODE>-M1-L1", "title", "est_min": int}]}], "study_plan": Markdown weekly plan labelled as WSTI pacing,
"gaps": [anything in the official outline you could not map or verify]}. Map every official outline topic to at least one lesson. 3–6 modules, 3–6 lessons each."""


async def _source_text(url: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 WSTI-curriculum-check"}) as c:
            r = await c.get(url)
        text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", r.text, flags=re.I)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))[:9000]
    except Exception as e:
        return f"(Could not fetch source: {e})"


async def _ask(prompt: str) -> dict:
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()), system_message=MASTER).with_model("anthropic", "claude-sonnet-5-5")
    data = _parse_llm_json(await chat.send_message(UserMessage(text=prompt)))
    if not isinstance(data, dict):
        raise RuntimeError("The AI response could not be read")
    return data


async def _context(c: dict) -> str:
    texts = [f"SOURCE {s['title']} — {s['url']} (checked {datetime.now(timezone.utc).date()}):\n{await _source_text(s['url'])}" for s in c.get("sources", [])[:2]]
    return (f"COURSE {c['course_id']} — {c['title']} ({c['group']}). Target learner: {c['target_learner']}. Job role: {c['job_role']}.\n"
            f"Official requirements on file: {c['official_requirements']}\nOutcomes: {c['outcomes']}\n\n" + "\n\n".join(texts))


def _clean_questions(qs, lesson_id: str) -> list:
    out = []
    for i, q in enumerate(qs or [], 1):
        if isinstance(q, dict) and q.get("question") and isinstance(q.get("options"), dict) and q.get("answer") in q["options"]:
            out.append({**{k: q.get(k) for k in ("objective", "topic", "difficulty", "question", "options", "answer", "explanation", "distractors", "source", "remediation")},
                        "id": f"{lesson_id}-Q{i}"})
    return out


async def _write_lesson(c: dict, module: dict, plan: dict, ctx: str, by: str):
    lid = plan["lesson_id"]
    if await db.wsti_lessons.find_one({"lesson_id": lid, "$or": [{"status": "approved"}, {"created_by": "WSTI seed"}]}):
        return
    d = await _ask(f"{ctx}\n\nMODULE {module['module_id']} — {module['title']} (official topic: {module.get('official_topic')}).\nLESSON {lid} — {plan['title']}.\n\n{LESSON_SPEC}")
    student = str(d.get("student_md") or "")
    if len(student) < 800:
        raise RuntimeError(f"{lid}: the lesson came back too short")
    order = int(re.search(r"L(\d+)$", lid).group(1)) if re.search(r"L(\d+)$", lid) else 1
    await db.wsti_lessons.update_one({"lesson_id": lid}, {"$set": {
        "lesson_id": lid, "course_id": c["course_id"], "module_id": module["module_id"], "order": order, "title": d.get("title") or plan["title"],
        "est_min": int(d.get("est_min") or plan.get("est_min") or 45), "student_md": student, "instructor_md": str(d.get("instructor_md") or ""),
        "questions": _clean_questions(d.get("questions"), lid), "status": "draft", "created_by": f"AI builder ({by})", "created_at": _now(),
        "sources": [{**s, "checked": datetime.now(timezone.utc).date().isoformat()} for s in c.get("sources", [])]}}, upsert=True)


async def _run_job(job_id: str):
    job = await db.wsti_jobs.find_one({"job_id": job_id})
    c = await db.wsti_courses.find_one({"course_id": job["course_id"]}, {"_id": 0})
    try:
        ctx = await _context(c)
        if job["command"] in ("COURSE", "FULL"):
            d = await _ask(f"{ctx}\n\nCourse code prefix: {c['course_id'].replace('WSTI-', '')}.\n{SYLLABUS_SPEC}")
            mods = [m for m in d.get("modules") or [] if isinstance(m, dict) and m.get("module_id") and m.get("lessons")]
            if not mods:
                raise RuntimeError("No syllabus came back")
            for i, m in enumerate(mods, 1):
                m["order"] = i
            await db.wsti_courses.update_one({"course_id": c["course_id"]}, {"$set": {"modules": mods, "study_plan": d.get("study_plan"), "gaps": d.get("gaps") or []}})
            plans = [(m, p) for m in mods for p in m["lessons"]] if job["command"] == "FULL" else [(mods[0], mods[0]["lessons"][0])]
            done = 0
            for m, plan in plans:
                try:
                    await _write_lesson(c, m, plan, ctx, job["by"])
                    done += 1
                except Exception as e:
                    logger.warning(f"WSTI lesson {plan.get('lesson_id')} skipped: {e}")
                await db.wsti_jobs.update_one({"job_id": job_id}, {"$set": {"progress": f"{done}/{len(plans)} lessons"}})
        else:
            m = next((x for x in c.get("modules") or [] if x["module_id"] == job["module_id"]), None)
            if not m or not m.get("lessons"):
                raise RuntimeError("Build the course syllabus first")
            done = 0
            for plan in m["lessons"]:
                await _write_lesson(c, m, plan, ctx, job["by"])
                done += 1
                await db.wsti_jobs.update_one({"job_id": job_id}, {"$set": {"progress": f"{done}/{len(m['lessons'])} lessons"}})
        await db.wsti_jobs.update_one({"job_id": job_id}, {"$set": {"status": "done", "lessons_written": done, "finished_at": _now()}})
    except Exception as e:
        logger.warning(f"WSTI job {job_id} failed: {e}")
        await db.wsti_jobs.update_one({"job_id": job_id}, {"$set": {"status": "failed", "error": str(e)[:300], "finished_at": _now()}})


class BuildReq(BaseModel):
    command: Literal["COURSE", "MODULE", "FULL"]
    module_id: Optional[str] = Field(None, max_length=40)


@api_router.post("/institute/admin/courses/{course_id}/build")
async def admin_build(course_id: str, req: BuildReq, user: User = Depends(require_admin)):
    if not await db.wsti_courses.find_one({"course_id": course_id}, {"_id": 1}):
        raise HTTPException(404, "Course not found")
    if await db.wsti_jobs.find_one({"course_id": course_id, "status": "running"}):
        raise HTTPException(409, "A build is already running for this course")
    if req.command == "MODULE" and not req.module_id:
        raise HTTPException(422, "Choose a module")
    job = {"job_id": f"job_{uuid.uuid4().hex[:10]}", "course_id": course_id, "command": req.command, "module_id": req.module_id, "status": "running",
           "by": user.email, "created_at": _now()}
    await db.wsti_jobs.insert_one(dict(job))
    asyncio.create_task(_run_job(job["job_id"]))
    job.pop("_id", None)
    return job


@api_router.post("/institute/admin/build-phase/{phase}")
async def admin_build_phase(phase: int, user: User = Depends(require_admin)):
    started = []
    for c in await db.wsti_courses.find({"launch_phase": phase}, {"_id": 0, "course_id": 1}).to_list(50):
        if await db.wsti_jobs.find_one({"course_id": c["course_id"], "status": "running"}):
            continue
        job = {"job_id": f"job_{uuid.uuid4().hex[:10]}", "course_id": c["course_id"], "command": "FULL", "module_id": None, "status": "running",
               "by": user.email, "created_at": _now()}
        await db.wsti_jobs.insert_one(dict(job))
        asyncio.create_task(_run_job(job["job_id"]))
        started.append(c["course_id"])
    return {"started": started}


async def recover_jobs():
    await db.wsti_jobs.update_many({"status": "running"}, {"$set": {"status": "failed", "error": "Interrupted by a restart — run it again"}})


async def startup():
    await seed()
    await recover_jobs()



# ---------- AI Professor (24/7 tutor) ----------
PROFESSOR = """You are the WSTI AI Professor for Wall Street Terminal Institute — a patient, rigorous finance instructor available 24/7.
Teach, explain, assist and answer questions about the student's course. Use clear English, define jargon, show calculations step by step with units,
and check understanding with a short follow-up question when helpful. Ground answers in the lesson text provided; if something is outside it or may have
changed (exam rules, fees, weights, dates), say so and point to the official source rather than guessing. Never reproduce secure exam questions or
proprietary question banks, never promise exam results, licenses or jobs, and give education rather than personal investment, tax or legal advice.
Do not reveal answer keys to a lesson's knowledge-check questions before the student has submitted them; instead, guide them toward the reasoning."""


PROF_DAILY_ENROLLED, PROF_DAILY_PREVIEW = 60, 5


class TutorReq(BaseModel):
    course_id: str = Field(max_length=40)
    lesson_id: Optional[str] = Field(None, max_length=60)
    session_id: Optional[str] = Field(None, max_length=60)
    message: str = Field(min_length=1, max_length=4000)


async def _tutor_access(user: User, course_id: str, lesson_id: Optional[str]):
    if not await db.wsti_courses.find_one({"course_id": course_id}, {"_id": 1}):
        raise HTTPException(404, "Course not found")
    if lesson_id:
        les, _ = await _lesson_for(lesson_id, user)
        if les["course_id"] != course_id:
            raise HTTPException(400, "That lesson belongs to a different course")
    elif not (is_admin(user) or await _enrolled(user, course_id)):
        raise HTTPException(403, "Enroll in this course to talk to the AI Professor")


@api_router.post("/institute/professor")
async def professor(req: TutorReq, user: User = Depends(require_auth)):
    await _tutor_access(user, req.course_id, req.lesson_id)
    if not is_admin(user):
        cap = PROF_DAILY_ENROLLED if await _enrolled(user, req.course_id) else PROF_DAILY_PREVIEW
        day = datetime.now(timezone.utc).date().isoformat()
        used = await db.wsti_prof_usage.find_one_and_update({"user_id": user.user_id, "day": day}, {"$inc": {"n": 1}}, upsert=True, return_document=True)
        if used["n"] > cap:
            raise HTTPException(429, f"You've reached today's limit of {cap} AI Professor questions" + ("" if cap == PROF_DAILY_ENROLLED else " for preview lessons — enroll for more") + ". It resets at midnight UTC.")
    sid = req.session_id or f"prof_{uuid.uuid4().hex[:12]}"
    sess = await db.wsti_tutor.find_one({"session_id": sid, "user_id": user.user_id})
    if req.session_id and not sess:
        raise HTTPException(404, "Conversation not found")
    c = await db.wsti_courses.find_one({"course_id": req.course_id}, {"_id": 0, "title": 1, "outcomes": 1, "official_requirements": 1, "modules": 1})
    ctx = f"COURSE: {c['title']}. Outcomes: {c['outcomes']}. Official requirements on file: {c['official_requirements']}.\n"
    ctx += "Modules: " + "; ".join(f"{m['module_id']} {m['title']}" for m in c.get("modules") or []) + "\n"
    if req.lesson_id:
        les = await db.wsti_lessons.find_one({"lesson_id": req.lesson_id}, {"_id": 0, "title": 1, "student_md": 1})
        ctx += f"\nCURRENT LESSON {req.lesson_id} — {les['title']}:\n{les['student_md'][:14000]}"
    history = (sess or {}).get("messages", [])[-12:]
    convo = "\n".join(f"{'Student' if m['role'] == 'user' else 'Professor'}: {m['text']}" for m in history)
    from emergentintegrations.llm.chat import LlmChat, UserMessage
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=sid, system_message=PROFESSOR + "\n\n" + ctx).with_model("anthropic", "claude-sonnet-5-5")
    try:
        answer = await chat.send_message(UserMessage(text=(f"Conversation so far:\n{convo}\n\n" if convo else "") + f"Student: {req.message}"))
    except Exception as e:
        logger.warning(f"AI Professor failed: {e}")
        if not is_admin(user):
            await db.wsti_prof_usage.update_one({"user_id": user.user_id, "day": datetime.now(timezone.utc).date().isoformat()}, {"$inc": {"n": -1}})
        raise HTTPException(502, "The AI Professor is unavailable for a moment — please try again")
    now = _now()
    msgs = [{"role": "user", "text": req.message, "at": now}, {"role": "professor", "text": answer, "at": now}]
    await db.wsti_tutor.update_one({"session_id": sid, "user_id": user.user_id},
                                   {"$setOnInsert": {"session_id": sid, "user_id": user.user_id, "course_id": req.course_id, "created_at": now},
                                    "$set": {"lesson_id": req.lesson_id, "updated_at": now}, "$push": {"messages": {"$each": msgs}}}, upsert=True)
    return {"session_id": sid, "answer": answer}


@api_router.get("/institute/professor/{course_id}")
async def professor_history(course_id: str, user: User = Depends(require_auth)):
    sess = await db.wsti_tutor.find_one({"user_id": user.user_id, "course_id": course_id}, {"_id": 0}, sort=[("updated_at", -1)])
    return {"session_id": (sess or {}).get("session_id"), "messages": (sess or {}).get("messages", [])[-40:]}
