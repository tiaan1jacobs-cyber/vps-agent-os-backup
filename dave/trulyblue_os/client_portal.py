from __future__ import annotations

import os
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field

from trulyblue_os.dashboard_api import ApprovalPatch, get_dashboard_approval, list_dashboard_approvals, update_dashboard_approval

COOKIE_NAME = "dave_client_review_session"


class ClientDecision(BaseModel):
    decision: str = Field(pattern="^(approve|changes)$")
    note: str = Field(default="", max_length=2000)


def _inside(path: Path, roots: list[Path]) -> bool:
    resolved = path.resolve()
    return any(resolved == root.resolve() or root.resolve() in resolved.parents for root in roots)


def _candidate_media(card: dict[str, Any], *, repo_root: Path, reports_root: Path) -> Path | None:
    candidates: list[str] = []
    for media in card.get("preview_media", []) or []:
        if isinstance(media, dict) and media.get("path"):
            candidates.append(str(media["path"]))
    candidates.extend(
        str(card.get(key) or "")
        for key in ("preview_video_path", "preview_story_path", "preview_feed_path", "preview_image_path")
    )
    for raw in candidates:
        if not raw:
            continue
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = repo_root / candidate
        if candidate.is_file() and _inside(candidate, [repo_root, reports_root]):
            return candidate.resolve()
    return None


def _client_cards(*, db_path: Path, repo_root: Path, reports_root: Path) -> list[dict[str, Any]]:
    cards = _latest_approval_batch(list_dashboard_approvals(db_path, repo_root=repo_root))
    visible: list[dict[str, Any]] = []
    for card in cards:
        if card.get("status") != "review":
            continue
        media_path = _candidate_media(card, repo_root=repo_root, reports_root=reports_root)
        media_kind = "video" if str(card.get("post_type")) == "reel" else "image"
        visible.append(
            {
                "workflow_id": str(card.get("workflow_id", "")),
                "post_type": str(card.get("post_type", "feed_post")),
                "caption": str(card.get("caption", "")),
                "hook": str(card.get("hook", "")),
                "cta": str(card.get("cta", "")),
                "hashtags": [str(tag) for tag in card.get("hashtags", []) or []],
                "scheduled_for": card.get("scheduled_for"),
                "recommended_time_local": card.get("recommended_time_local") or card.get("posting_window"),
                "media_kind": media_kind,
                "media_url": f"/media/{card.get('workflow_id', '')}" if media_path else None,
            }
        )
    return visible


def _approval_timestamp(item: dict[str, Any]) -> float:
    for raw in (item.get("run_id"), item.get("created_at"), item.get("updated_at")):
        if not raw:
            continue
        try:
            return datetime.fromisoformat(str(raw).replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
    return 0.0


def _latest_approval_batch(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not cards:
        return []
    newest_by_run: dict[str, float] = {}
    for card in cards:
        run_id = str(card.get("run_id") or "")
        if run_id:
            newest_by_run[run_id] = max(newest_by_run.get(run_id, 0.0), _approval_timestamp(card))
    if not newest_by_run:
        return cards[:5]
    latest_run_id = max(newest_by_run, key=newest_by_run.get)
    return [card for card in cards if card.get("run_id") == latest_run_id]


def _portal_html() -> str:
    return r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Truly Group · Content Review</title>
<style>
:root{font-family:Inter,ui-sans-serif,system-ui,-apple-system,sans-serif;color:#f8f4ec;background:#140d19;--muted:#b9aeb5;--gold:#f0a868;--line:#3a2938}
*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(circle at 20% 0,#3a2030 0,#140d19 46%,#0d0911 100%)}
.shell{max-width:900px;margin:0 auto;padding:28px 18px 60px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:30px}.brand{display:flex;align-items:center;gap:12px}.mark{display:grid;place-items:center;width:38px;height:38px;border-radius:12px;background:linear-gradient(135deg,#f4c789,#ad5f4b);font-weight:800}.brand b{font-size:18px}.brand small{display:block;color:var(--muted);margin-top:3px}.client-badge{font-size:11px;text-transform:uppercase;letter-spacing:.14em;color:#8be0bb;border:1px solid #8be0bb55;border-radius:999px;padding:8px 11px}
h1{font-size:clamp(28px,5vw,46px);letter-spacing:-.04em;margin:0 0 9px}.lead{color:var(--muted);max-width:650px;line-height:1.55;margin:0 0 24px}.progress{height:6px;background:#2d2030;border-radius:99px;overflow:hidden;margin:14px 0 24px}.progress i{display:block;height:100%;background:linear-gradient(90deg,#f0a868,#8be0bb);border-radius:inherit;transition:width .25s}
.card{border:1px solid var(--line);background:#1b111dcd;border-radius:22px;overflow:hidden;box-shadow:0 20px 70px #0005;margin-top:20px}.media{background:#08060a;display:grid;place-items:center;min-height:230px}.media img,.media video{display:block;max-width:100%;max-height:620px;width:100%;object-fit:contain}.body{padding:22px}.eyebrow{font-size:11px;text-transform:uppercase;letter-spacing:.16em;color:var(--gold);margin-bottom:12px}.hook{font-size:20px;line-height:1.3;font-weight:650;margin:0 0 20px}.label{font-size:10px;text-transform:uppercase;letter-spacing:.16em;color:#897c88;margin-bottom:7px}.caption{color:#ddd4d9;line-height:1.6;margin:0 0 18px}.cta{display:inline-block;border:1px solid #f0a86866;background:#f0a86815;color:#ffd29e;border-radius:999px;padding:9px 12px;margin-bottom:14px}.tags{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:22px}.tag{color:#bce9d4;border:1px solid #8be0bb44;border-radius:999px;padding:5px 8px;font-size:12px}.meta{color:var(--muted);font-size:12px;border-top:1px solid var(--line);padding-top:14px;margin-top:6px}.actions{display:grid;grid-template-columns:1fr 1.35fr;gap:10px;margin-top:20px}.button{border:0;border-radius:12px;padding:13px 15px;font-weight:700;cursor:pointer;font-size:14px}.approve{background:#8be0bb;color:#102019}.changes{background:#2a1e2b;color:#f4d7b0;border:1px solid #f0a86866}.note{width:100%;min-height:96px;border:1px solid var(--line);border-radius:12px;background:#100b13;color:#fff;padding:12px;resize:vertical;margin-top:12px;font:inherit}.empty{text-align:center;padding:58px 22px;border:1px solid var(--line);border-radius:22px;background:#1b111d}.empty strong{font-size:24px}.empty p{color:var(--muted);line-height:1.55}.error{color:#ffadad;background:#3c171c;border:1px solid #ff7f7f55;padding:14px;border-radius:12px}.foot{text-align:center;color:#817580;font-size:11px;margin-top:28px;line-height:1.5}@media(max-width:620px){.top{align-items:flex-start}.client-badge{font-size:9px}.actions{grid-template-columns:1fr}.body{padding:17px}}
</style></head>
<body><main class="shell"><header class="top"><div class="brand"><div class="mark">TB</div><div><b>Truly Group</b><small>Private content review</small></div></div><div class="client-badge">Client access only</div></header><h1>Review this week’s content</h1><p class="lead">Please review each Instagram post below. Approve the content you are happy with, or request changes and leave a note for Dave.</p><div id="app"><p class="lead">Loading review items…</p></div><p class="foot">This review link only gives access to content approval. It does not provide access to the VPS, Hermes, Google Drive, files or the marketing system.</p></main>
<script>
const app=document.getElementById('app');let items=[];let index=0;
const esc=(s)=>String(s??'').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
function render(){if(!items.length){app.innerHTML='<div class="empty"><strong>Nothing waiting for review</strong><p>Dave has no new content waiting for your decision right now.</p></div>';return}const x=items[index];const pct=Math.round(index/items.length*100);const media=x.media_url?(x.media_kind==='video'?`<video controls playsinline preload="metadata" src="${esc(x.media_url)}"></video>`:`<img src="${esc(x.media_url)}" alt="Truly Group Instagram content preview">`):'<div class="empty">Media preview unavailable</div>';app.innerHTML=`<div class="meta">Reviewing item ${index+1} of ${items.length}</div><div class="progress"><i style="width:${pct}%"></i></div><article class="card"><div class="media">${media}</div><div class="body"><div class="eyebrow">Instagram ${esc(x.post_type)}</div><div class="label">Opening line</div><p class="hook">${esc(x.hook)}</p><div class="label">Caption</div><p class="caption">${esc(x.caption)}</p><div class="cta">${esc(x.cta)} →</div><div class="tags">${x.hashtags.map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</div><div class="meta">Recommended slot: ${esc(x.recommended_time_local||'Dave will recommend a slot')}</div><div class="actions"><button class="button changes" onclick="askChanges()">Request changes</button><button class="button approve" onclick="decide('approve')">Looks great — approve</button></div><div id="noteBox"></div></div></article>`}
function askChanges(){document.getElementById('noteBox').innerHTML='<textarea id="note" class="note" placeholder="Tell Dave what you would like changed…"></textarea><button class="button changes" style="margin-top:10px;width:100%" onclick="decide(\'changes\')">Send feedback to Dave</button>'}
async function decide(decision){const note=document.getElementById('note')?.value||'';if(decision==='changes'&&!note.trim()){alert('Please add a short note so Dave knows what to change.');return}const r=await fetch('/api/review/'+encodeURIComponent(items[index].workflow_id),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({decision,note})});if(!r.ok){alert('The decision could not be saved. Please refresh and try again.');return}index++;render()}
async function load(){const r=await fetch('/api/review');if(r.status===401){app.innerHTML='<div class="error">This invite link is missing or has expired. Please ask Dave for a new review invite.</div>';return}if(!r.ok){app.innerHTML='<div class="error">The review portal is temporarily unavailable.</div>';return}items=await r.json();render()}load();
</script></body></html>'''


def create_app(*, db_path: Path | str, repo_root: Path | str, reports_root: Path | str, token: str, secure_cookie: bool = True) -> FastAPI:
    db_path = Path(db_path)
    repo_root = Path(repo_root)
    reports_root = Path(reports_root)
    if not token:
        raise RuntimeError("DAVE_CLIENT_PORTAL_TOKEN is required")

    app = FastAPI(title="Truly Group Client Review Portal", docs_url=None, redoc_url=None, openapi_url=None)

    def require_session(request: Request) -> None:
        value = request.cookies.get(COOKIE_NAME, "")
        if not value or not secrets.compare_digest(value, token):
            raise HTTPException(status_code=401, detail="client review session required")

    @app.get("/invite")
    def invite(token_value: str = Query("", alias="token")) -> RedirectResponse:
        if not token_value or not secrets.compare_digest(token_value, token):
            raise HTTPException(status_code=403, detail="invalid invite")
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(COOKIE_NAME, token, max_age=60 * 60 * 24 * 30, httponly=True, secure=secure_cookie, samesite="lax", path="/")
        return response

    @app.post("/logout")
    def logout() -> RedirectResponse:
        response = RedirectResponse("/", status_code=303)
        response.delete_cookie(COOKIE_NAME, path="/")
        return response

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request) -> HTMLResponse:
        try:
            require_session(request)
        except HTTPException:
            return HTMLResponse("<h1>Private review portal</h1><p>Use the invite link supplied by Truly Group.</p>", status_code=401)
        return HTMLResponse(_portal_html())

    @app.get("/api/review")
    def review(request: Request) -> list[dict[str, Any]]:
        require_session(request)
        return _client_cards(db_path=db_path, repo_root=repo_root, reports_root=reports_root)

    @app.post("/api/review/{workflow_id}")
    def decide(workflow_id: str, decision: ClientDecision, request: Request) -> dict[str, Any]:
        require_session(request)
        card = get_dashboard_approval(db_path, workflow_id, repo_root=repo_root)
        if card.get("status") != "review":
            raise HTTPException(status_code=409, detail="item is no longer waiting for review")
        if decision.decision == "approve":
            update_dashboard_approval(db_path, workflow_id, ApprovalPatch(status="approved", scheduled_for=card.get("scheduled_for"), author="Client"))
        else:
            update_dashboard_approval(db_path, workflow_id, ApprovalPatch(status="draft", note=decision.note.strip(), author="Client"))
        return {"ok": True, "workflow_id": workflow_id, "decision": decision.decision}

    @app.get("/media/{workflow_id}")
    def media(workflow_id: str, request: Request):
        require_session(request)
        card = get_dashboard_approval(db_path, workflow_id, repo_root=repo_root)
        path = _candidate_media(card, repo_root=repo_root, reports_root=reports_root)
        if card.get("status") != "review" or path is None:
            raise HTTPException(status_code=404, detail="review media not found")
        return FileResponse(path)

    return app


_token = os.environ.get("DAVE_CLIENT_PORTAL_TOKEN", "")
if _token:
    app = create_app(
        db_path=Path(os.environ.get("DAVE_CLIENT_PORTAL_DB", "data/trulyblue.sqlite")),
        repo_root=Path(os.environ.get("DAVE_CLIENT_PORTAL_ROOT", ".")),
        reports_root=Path(os.environ.get("DAVE_CLIENT_PORTAL_REPORTS", "reports")),
        token=_token,
        secure_cookie=os.environ.get("DAVE_CLIENT_PORTAL_SECURE_COOKIE", "1") != "0",
    )
else:
    app = FastAPI(title="Truly Group Client Review Portal", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/")
    def unconfigured() -> dict[str, str]:
        raise HTTPException(status_code=503, detail="client portal is not configured")
