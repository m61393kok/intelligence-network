"""WSTI completion certificates: pass every approved lesson quiz (80%+) in an enrolled course."""
import secrets

from fastapi import Depends, HTTPException

from server import api_router, db, User, require_auth
import institute

PASS = 0.8


async def _progress(user: User, course_id: str) -> dict:
    lessons = await db.wsti_lessons.find({"course_id": course_id, "status": "approved"}, {"_id": 0, "lesson_id": 1, "title": 1}).sort([("module_id", 1), ("order", 1)]).to_list(500)
    ids = [x["lesson_id"] for x in lessons]
    passed = {a["lesson_id"] async for a in db.wsti_attempts.find({"user_id": user.user_id, "lesson_id": {"$in": ids}, "total": {"$gt": 0}, "counts": {"$ne": False}}, {"_id": 0})
              if a["score"] / a["total"] >= PASS}
    cert = await db.wsti_certificates.find_one({"user_id": user.user_id, "course_id": course_id}, {"_id": 0, "cert_id": 1})
    return {"lessons": [{**x, "passed": x["lesson_id"] in passed} for x in lessons], "passed": len(passed), "total": len(ids),
            "eligible": bool(ids) and len(passed) == len(ids), "cert_id": cert and cert["cert_id"], "pass_mark": int(PASS * 100)}


@api_router.get("/institute/courses/{course_id}/progress")
async def progress(course_id: str, user: User = Depends(require_auth)):
    return await _progress(user, course_id)


@api_router.post("/institute/courses/{course_id}/certificate")
async def claim(course_id: str, user: User = Depends(require_auth)):
    if not await institute._enrolled(user, course_id):
        raise HTTPException(403, "Enroll in this course to earn its certificate")
    p = await _progress(user, course_id)
    if p["cert_id"]:
        return {"cert_id": p["cert_id"]}
    if not p["eligible"]:
        raise HTTPException(400, f"Pass every lesson quiz ({p['passed']} of {p['total']} so far, {p['pass_mark']}% or better) to earn the certificate")
    c = await db.wsti_courses.find_one({"course_id": course_id}, {"_id": 0, "title": 1, "code": 1})
    cert = {"cert_id": f"WSTI-{secrets.token_hex(5).upper()}", "user_id": user.user_id, "course_id": course_id, "name": user.name or user.email.split("@")[0],
            "course_title": c["title"], "course_code": c.get("code", course_id), "lessons": p["total"], "issued_at": institute._now()}
    await db.wsti_certificates.update_one({"user_id": user.user_id, "course_id": course_id}, {"$setOnInsert": cert}, upsert=True)
    doc = await db.wsti_certificates.find_one({"user_id": user.user_id, "course_id": course_id}, {"_id": 0, "cert_id": 1})
    return {"cert_id": doc["cert_id"]}


@api_router.get("/public/certificates/{cert_id}")
async def verify(cert_id: str):
    doc = await db.wsti_certificates.find_one({"cert_id": cert_id}, {"_id": 0, "user_id": 0})
    if not doc:
        raise HTTPException(404, "Certificate not found")
    return doc
