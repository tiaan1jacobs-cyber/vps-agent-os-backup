from __future__ import annotations

import json
import html
from pathlib import Path
from typing import Any

from trulyblue_os.media_prep import prepare_image_assets


WORKER_CHAIN = ["research", "content_picker", "edit_planner", "writer_worker", "post_prep", "approval"]


def build_approval_cards(content_batch: list[dict[str, Any]] | dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(content_batch, dict) and "packages" in content_batch:
        return [_approval_card_from_package(package) for package in content_batch.get("packages", [])]

    cards = []
    for item in content_batch:
        cards.append(
            {
                **item,
                "status": "needs_approval",
                "approve_action": "approve",
                "reject_action": "reject",
                "change_action": "request_change",
                "worker_chain": item.get("worker_chain", WORKER_CHAIN),
                "approval_summary": item.get("approval_summary", "Waiting for Tiaan approval before scheduling or posting."),
            }
        )
    return cards


def write_approval_dashboard(cards: list[dict[str, Any]], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "approval_cards.json"
    html_path = output / "approval_dashboard.html"
    cards = _ensure_preview_assets(cards, output)
    json_path.write_text(json.dumps(cards, indent=2, sort_keys=True), encoding="utf-8")
    html_path.write_text(_render_html(cards), encoding="utf-8")
    return {"json_path": str(json_path), "html_path": str(html_path)}


def _render_html(cards: list[dict[str, Any]]) -> str:
    card_html = []
    for index, card in enumerate(cards):
        hashtags = " ".join(card.get("hashtags", []))
        ai_prompt = f"<p><strong>AI visual prompt:</strong> {html.escape(card.get('ai_visual_prompt', ''))}</p>" if card.get("ai_visual_prompt") else ""
        media_preview = _render_media_preview(card)
        workflow_meta = (
            f"<p class='workflow'>Workflow ID: <code>{html.escape(str(card.get('workflow_id', '')))}</code></p>"
            if card.get("workflow_id")
            else ""
        )
        action_hint = _render_workflow_action_hint(card)
        learning_panel = _render_learning_panel(card)
        chain_text = " → ".join(card.get("worker_chain", []))
        approval_summary = html.escape(str(card.get("approval_summary", "Waiting for Tiaan approval before scheduling or posting.")))
        card_html.append(
            f"""
            <section class='card' id='card-{index}' data-status='{html.escape(card['status'])}' data-workflow-id='{html.escape(str(card.get('workflow_id', '')))}' data-scheduled-for='{html.escape(str(card.get('scheduled_for', '')))}'>
              <div class='top'>
                <div>
                  <h2>{html.escape(card['asset_name'])}</h2>
                  <p class='meta'>{html.escape(card['post_type'])} · {html.escape(card['posting_window'])} · {html.escape(card['generation_mode'])}</p>
                </div>
                <span class='status' id='status-{index}'>{html.escape(card['status'])}</span>
              </div>
              {media_preview}
              <p><strong>Hook:</strong> {html.escape(card['hook'])}</p>
              <p><strong>Caption:</strong> {html.escape(card['caption'])}</p>
              <p><strong>CTA:</strong> {html.escape(card['cta'])}</p>
              <p><strong>Hashtags:</strong> {html.escape(hashtags)}</p>
              <p><strong>Cover text:</strong> {html.escape(card['cover_text'])}</p>
              <p><strong>Worker chain:</strong> {html.escape(chain_text)}</p>
              <p><strong>Approval status:</strong> {approval_summary}</p>
              {workflow_meta}
              {action_hint}
              {ai_prompt}
              <p><strong>Why Dave picked it:</strong> {html.escape(card['reason'])}</p>
              {learning_panel}
              <div class='actions'>
                <button onclick="setStatus({index}, 'approved')">Approve</button>
                <button onclick="setStatus({index}, 'rejected')">Reject</button>
                <button onclick="setStatus({index}, 'changes_requested')">Request change</button>
              </div>
            </section>
            """
        )
    return f"""
    <!doctype html>
    <html>
    <head>
      <meta charset='utf-8'>
      <title>Dave Approval Dashboard</title>
      <style>
        body {{ font-family: Arial, sans-serif; background: #0f172a; color: #e5e7eb; margin: 0; padding: 24px; }}
        h1 {{ margin-top: 0; }}
        .grid {{ display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); }}
        .card {{ background: #111827; border: 1px solid #334155; border-radius: 16px; padding: 18px; box-shadow: 0 8px 24px rgba(0,0,0,.25); }}
        .top {{ display: flex; justify-content: space-between; gap: 12px; align-items: start; }}
        .meta {{ color: #94a3b8; margin-top: 4px; }}
        .workflow {{ color: #93c5fd; font-size: 14px; }}
        .workflow-hint {{ color: #cbd5e1; font-size: 13px; background: #0b1220; padding: 10px 12px; border-radius: 10px; overflow-x: auto; }}
        .learning {{ color: #dbeafe; font-size: 13px; background: #102033; border: 1px solid #1d4ed8; padding: 10px 12px; border-radius: 10px; }}
        .learning ul {{ margin: 8px 0 0 18px; padding: 0; }}
        .status {{ background: #f59e0b; color: #111827; padding: 6px 10px; border-radius: 999px; font-weight: 700; }}
        .preview {{ margin: 14px 0; }}
        .preview img, .preview video {{ width: 100%; max-height: 360px; object-fit: cover; border-radius: 12px; border: 1px solid #334155; background: #020617; }}
        .actions {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }}
        button {{ border: 0; border-radius: 10px; padding: 10px 14px; font-weight: 700; cursor: pointer; }}
        button:nth-child(1) {{ background: #22c55e; color: #052e16; }}
        button:nth-child(2) {{ background: #ef4444; color: white; }}
        button:nth-child(3) {{ background: #38bdf8; color: #082f49; }}
      </style>
      <script>
        // The report is commonly opened directly from disk (file://), where a
        // relative /api URL points at the local file system instead of Dave's
        // API. Keep the dashboard route-relative when hosted, but target the
        // localhost API explicitly for the standalone report.
        const API_BASE = window.location.protocol === 'file:' ? 'http://127.0.0.1:8000' : '';
        async function setStatus(index, status) {{
          const card = document.getElementById(`card-${{index}}`);
          const badge = document.getElementById(`status-${{index}}`);
          if (!card || !badge) return;
          const workflowId = card.dataset.workflowId;
          if (!workflowId) {{
            window.alert('This card has no workflow ID and cannot be persisted.');
            return;
          }}
          const apiStatus = status === 'changes_requested' ? 'draft' : status;
          const response = await fetch(`${{API_BASE}}/api/approvals/${{encodeURIComponent(workflowId)}}`, {{
            method: 'PATCH',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{
              status: apiStatus,
              scheduled_for: status === 'approved' ? (card.dataset.scheduledFor || null) : null,
              author: 'Tiaan'
            }})
          }});
          if (!response.ok) {{
            window.alert(`Dave could not save this decision (${{response.status}}).`);
            return;
          }}
          card.dataset.status = status;
          badge.textContent = status;
          if (status === 'approved') badge.style.background = '#22c55e';
          else if (status === 'rejected') badge.style.background = '#ef4444';
          else if (status === 'changes_requested') badge.style.background = '#38bdf8';
          else badge.style.background = '#f59e0b';
        }}
      </script>
    </head>
    <body>
      <h1>Dave Approval Dashboard</h1>
      <p>Review the cards below. These are the final things Tiaan should inspect before posting.</p>
      <div class='grid'>
        {''.join(card_html)}
      </div>
    </body>
    </html>
    """


def _approval_card_from_package(package: dict[str, Any]) -> dict[str, Any]:
    payload = dict(package.get("approval_payload", {}))
    return {
        **payload,
        "asset_name": package.get("asset_name", payload.get("asset_name", "Unknown asset")),
        "status": "needs_approval",
        "approve_action": "approve",
        "reject_action": "reject",
        "change_action": "request_change",
        "package_dir": package.get("package_dir", ""),
        "local_asset_path": package.get("local_asset_path", payload.get("local_asset_path", "")),
        "preview_image_path": package.get("preview_image_path", payload.get("preview_image_path", "")),
        "worker_chain": WORKER_CHAIN,
        "approval_summary": "Waiting for Tiaan approval before scheduling or posting.",
    }


def _render_learning_panel(card: dict[str, Any]) -> str:
    summary = card.get("learning_summary") or {}
    picker_reasons = [str(item) for item in summary.get("picker_reasons", [])]
    writer_guidance = [str(item) for item in summary.get("writer_learning_guidance", [])]
    if not picker_reasons and not writer_guidance and not summary.get("writer_learning_applied"):
        return ""
    lines = ["<div class='learning'><strong>Dave learning used</strong><ul>"]
    for reason in picker_reasons[:5]:
        lines.append(f"<li>Picker: {html.escape(reason)}</li>")
    for guidance in writer_guidance[:5]:
        lines.append(f"<li>Writer: {html.escape(guidance)}</li>")
    if summary.get("writer_learning_applied") and not writer_guidance:
        lines.append("<li>Writer: copy was adjusted from the learning report.</li>")
    lines.append("</ul></div>")
    return "".join(lines)


def _render_media_preview(card: dict[str, Any]) -> str:
    previews = []
    video_path = card.get("preview_video_path")
    if video_path:
        previews.append(f"<video controls src='file://{html.escape(str(video_path))}'></video>")
    image_path = card.get("preview_image_path")
    if image_path:
        previews.append(f"<img src='file://{html.escape(str(image_path))}' alt='{html.escape(card['asset_name'])} preview'>")
    if not previews:
        return ""
    return f"<div class='preview'>{''.join(previews)}</div>"


def _render_workflow_action_hint(card: dict[str, Any]) -> str:
    workflow_id = card.get("workflow_id")
    if not workflow_id:
        return ""
    command = f"python scripts/manage_dave_approval.py --db data/trulyblue.sqlite approve {workflow_id} --actor Tiaan"
    return f"<p class='workflow-hint'><strong>Approval command:</strong> <code>{html.escape(command)}</code></p>"


def _ensure_preview_assets(cards: list[dict[str, Any]], output_dir: Path) -> list[dict[str, Any]]:
    preview_dir = output_dir / "preview_media"
    preview_dir.mkdir(parents=True, exist_ok=True)
    enriched = []
    for index, card in enumerate(cards):
        updated = dict(card)
        if not updated.get("preview_image_path") and not updated.get("preview_video_path"):
            local_asset = _resolve_local_asset_path(updated)
            if local_asset:
                updated["local_asset_path"] = str(local_asset)
                updated["source_asset_status"] = "exact_local_asset_found"
                prepared = prepare_image_assets(local_asset, preview_dir / f"card_{index + 1}", updated.get("cover_text", ""))
                if prepared.get("status") == "prepared":
                    updated["preview_image_path"] = prepared["feed_4x5"]
                    updated["preview_story_path"] = prepared["story_9x16"]
                else:
                    updated["source_asset_status"] = "preview_generation_failed"
                    _write_svg_preview(updated, preview_dir, index)
            else:
                updated["local_asset_path"] = ""
                updated["source_asset_status"] = "missing_exact_local_asset"
                updated["source_asset_note"] = "Exact local source image was not found; Dave used a placeholder instead of a similar-looking file."
                _write_svg_preview(updated, preview_dir, index)
        enriched.append(updated)
    return enriched


def _render_preview_svg(card: dict[str, Any]) -> str:
    title = html.escape(str(card.get("asset_name", "Preview")))
    hook = html.escape(str(card.get("hook", "")))
    cover = html.escape(str(card.get("cover_text", "")))
    return f"""<svg xmlns='http://www.w3.org/2000/svg' width='1080' height='1350' viewBox='0 0 1080 1350'>
  <rect width='1080' height='1350' fill='#0f172a'/>
  <rect x='60' y='60' width='960' height='1230' rx='36' fill='#111827' stroke='#334155' stroke-width='4'/>
  <text x='100' y='180' fill='#38bdf8' font-size='42' font-family='Arial, sans-serif'>Dave Preview</text>
  <text x='100' y='280' fill='white' font-size='58' font-weight='700' font-family='Arial, sans-serif'>{title}</text>
  <foreignObject x='100' y='360' width='880' height='420'>
    <div xmlns='http://www.w3.org/1999/xhtml' style='color:white;font-size:56px;font-family:Arial,sans-serif;font-weight:700;line-height:1.2;'>
      {hook}
    </div>
  </foreignObject>
  <rect x='100' y='1080' width='880' height='140' rx='24' fill='#1d4ed8'/>
  <text x='540' y='1165' text-anchor='middle' fill='white' font-size='64' font-weight='700' font-family='Arial, sans-serif'>{cover}</text>
 </svg>"""


def _write_svg_preview(card: dict[str, Any], preview_dir: Path, index: int) -> None:
    preview_path = preview_dir / f"card_{index + 1}.svg"
    preview_path.write_text(_render_preview_svg(card), encoding="utf-8")
    card["preview_image_path"] = str(preview_path)


def _candidate_asset_names(asset_name: str) -> list[str]:
    return [Path(asset_name).name]


def _is_exact_asset_match(asset_name: str, path: Path) -> bool:
    return path.name.casefold() == Path(asset_name).name.casefold()


def _resolve_local_asset_path(card: dict[str, Any], search_roots: list[Path] | None = None) -> Path | None:
    explicit = card.get("local_asset_path")
    asset_name = str(card.get("asset_name", "")).strip()
    if explicit:
        explicit_path = Path(str(explicit)).expanduser()
        if explicit_path.exists() and asset_name and _is_exact_asset_match(asset_name, explicit_path):
            return explicit_path
    if not asset_name:
        return None
    roots = search_roots or [
        Path.home() / "Downloads" / "_Projects" / "Truly Group",
        Path.home() / "Downloads",
    ]
    for candidate_name in _candidate_asset_names(asset_name):
        for root in roots:
            if not root.exists():
                continue
            matches = sorted(root.rglob(candidate_name))
            if matches:
                return matches[0]
    return None
