from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from trulyblue_os.runtime_paths import composio_executable
from typing import Any, Callable


DEFAULT_COMPOSIO_ACCOUNT_NAME = "TrulyBlueLive"
DEFAULT_COMPOSIO_CLI = composio_executable()


def build_composio_publish_request(
    meta_payload: dict[str, Any],
    *,
    account_name: str = DEFAULT_COMPOSIO_ACCOUNT_NAME,
    tool_slug: str = "",
) -> dict[str, Any]:
    body = meta_payload.get("body", {})
    return {
        "asset_name": meta_payload.get("asset_name", "unknown"),
        "workflow_id": meta_payload.get("workflow_id", ""),
        "account_name": account_name,
        "tool_slug": tool_slug,
        "arguments": {
            "caption": body.get("caption", ""),
            "media_path": body.get("media_path", ""),
            "media_type": body.get("media_type", "IMAGE"),
            "source_image_path": body.get("source_image_path", ""),
            "source_video_path": body.get("source_video_path", ""),
        },
    }


def execute_composio_publish(
    request: dict[str, Any],
    *,
    api_key: str | None = None,
    client_factory: Callable[[str], Any] | None = None,
    cli_runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> dict[str, Any]:
    if api_key is None and client_factory is None:
        return _execute_composio_cli_publish(request, cli_runner=cli_runner)
    _load_local_env(Path.cwd())
    resolved_key = api_key if api_key is not None else os.getenv("COMPOSIO_API_KEY", "")
    if not resolved_key:
        return _failed("Composio API key is missing for live publishing.", external_blocker=True)
    media_path = str(request.get("arguments", {}).get("media_path", "") or "")
    if not media_path:
        return _failed("No media path is available for Composio live publishing.", external_blocker=False)
    try:
        client = client_factory(resolved_key) if client_factory else _default_client(resolved_key)
        account = _find_connected_account(client.connected_accounts.list().items, request.get("account_name", DEFAULT_COMPOSIO_ACCOUNT_NAME))
        if account is None:
            return _failed(f"Connected Composio account '{request.get('account_name', DEFAULT_COMPOSIO_ACCOUNT_NAME)}' was not found.", external_blocker=True)
        tool_slug = str(request.get("tool_slug", "") or _discover_publish_tool_slug(client, account))
        if not tool_slug:
            return _failed("No Composio Instagram publish tool could be discovered for the connected account.", external_blocker=True)
        response = client.tools.execute(
            slug=tool_slug,
            arguments=request.get("arguments", {}),
            connected_account_id=_value(account, "id", ""),
            user_id=_value(account, "user_id", ""),
        )
        if getattr(response, "successful", False):
            data = getattr(response, "data", {}) or {}
            remote_post_id = str(data.get("id") or data.get("post_id") or data.get("media_publish_id") or data.get("postId") or "")
            return {
                "status": "posted",
                "would_publish": True,
                "publish_provider": "composio",
                "remote_post_id": remote_post_id,
                "tool_slug": tool_slug,
                "connected_account_id": _value(account, "id", ""),
            }
        error = str(getattr(response, "error", "") or "Composio tool execution failed.")
        return _failed(error, external_blocker=True, tool_slug=tool_slug, connected_account_id=_value(account, "id", ""))
    except Exception as exc:
        return _failed(f"Composio live publish blocked: {exc}", external_blocker=True)


def _default_client(api_key: str):
    from composio import Composio

    return Composio(api_key=api_key)


def _execute_composio_cli_publish(
    request: dict[str, Any],
    *,
    cli_runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> dict[str, Any]:
    arguments = request.get("arguments", {}) or {}
    media_path = str(arguments.get("media_path", "") or "")
    if not media_path:
        return _failed("No media path is available for Composio CLI live publishing.", external_blocker=False)
    caption = str(arguments.get("caption", "") or "")
    if not caption.strip():
        return _failed("No caption is available for Composio CLI live publishing.", external_blocker=False)

    account_name = str(request.get("account_name") or DEFAULT_COMPOSIO_ACCOUNT_NAME)
    expected_username = str(request.get("expected_instagram_username") or "")
    expected_user_id = str(request.get("expected_instagram_user_id") or request.get("instagram_user_id") or "")
    if not expected_username or not expected_user_id:
        return _failed(
            "Verified Instagram username and user ID are required for live publishing.",
            external_blocker=True,
        )

    runner = cli_runner or subprocess.run
    preflight_command = [
        DEFAULT_COMPOSIO_CLI,
        "execute",
        "INSTAGRAM_GET_USER_INFO",
        "--account",
        account_name,
        "-d",
        json.dumps({"ig_user_id": expected_user_id, "graph_api_version": "v21.0"}),
    ]
    preflight = _run_composio_cli_json(preflight_command, runner=runner)
    profile = preflight.get("data") if isinstance(preflight.get("data"), dict) else {}
    actual_username = str(profile.get("username") or "")
    actual_user_id = str(profile.get("id") or "")
    if not preflight.get("successful") or actual_username.casefold() != expected_username.casefold() or actual_user_id != expected_user_id:
        return _failed(
            f"Instagram preflight mismatch: got @{actual_username} ({actual_user_id}); expected @{expected_username} ({expected_user_id}).",
            external_blocker=True,
            tool_slug="INSTAGRAM_GET_USER_INFO",
        )

    create_payload = _build_cli_create_media_payload(media_path=media_path, caption=caption, ig_user_id=expected_user_id)
    create_command = [DEFAULT_COMPOSIO_CLI, "execute", "INSTAGRAM_POST_IG_USER_MEDIA", "--account", account_name, "-d", json.dumps(create_payload)]
    create_result = _run_composio_cli_json(
        create_command,
        runner=runner,
    )
    if not create_result.get("successful"):
        return _failed(str(create_result.get("error") or create_result), external_blocker=True, tool_slug="INSTAGRAM_POST_IG_USER_MEDIA")

    creation_id = _extract_id(create_result)
    if not creation_id:
        return _failed("Composio CLI did not return a media creation ID.", external_blocker=True, tool_slug="INSTAGRAM_POST_IG_USER_MEDIA")

    publish_payload = {"ig_user_id": "me", "creation_id": creation_id, "max_wait_seconds": 60}
    publish_payload["ig_user_id"] = expected_user_id
    publish_command = [
        DEFAULT_COMPOSIO_CLI,
        "execute",
        "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH",
        "--account",
        account_name,
        "-d",
        json.dumps(publish_payload),
    ]
    publish_result = _run_composio_cli_json(
        publish_command,
        runner=runner,
    )
    if not publish_result.get("successful"):
        return _failed(str(publish_result.get("error") or publish_result), external_blocker=True, tool_slug="INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH", creation_id=creation_id)

    return {
        "status": "posted",
        "would_publish": True,
        "publish_provider": "composio",
        "remote_post_id": _extract_id(publish_result),
        "creation_id": creation_id,
        "tool_slug": "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH",
    }


def _build_cli_create_media_payload(*, media_path: str, caption: str, ig_user_id: str) -> dict[str, Any]:
    payload = {"ig_user_id": ig_user_id, "caption": caption}
    suffix = Path(media_path).suffix.lower()
    if suffix in {".mp4", ".mov", ".webm", ".m4v"}:
        payload["video_file"] = media_path
        payload["media_type"] = "REELS"
    else:
        payload["image_file"] = media_path
    return payload


def _run_composio_cli_json(command: list[str], *, runner: Callable[..., subprocess.CompletedProcess[str]]) -> dict[str, Any]:
    try:
        result = runner(command, capture_output=True, text=True, check=True, cwd=str(Path.cwd()))
    except subprocess.CalledProcessError as exc:
        return {"successful": False, "error": (exc.stderr or exc.stdout or str(exc)).strip()}
    try:
        return json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return {"successful": False, "error": (result.stdout or result.stderr or "Composio CLI returned non-JSON output.").strip()}


def _extract_id(payload: dict[str, Any]) -> str:
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    for key in ("id", "creation_id", "media_publish_id", "post_id", "postId"):
        value = data.get(key) if isinstance(data, dict) else None
        if value:
            return str(value)
    return ""


def _discover_publish_tool_slug(client: Any, account: Any) -> str:
    user_id = str(_value(account, "user_id", "") or "")
    toolkit_slug = str(_value(_value(account, "toolkit", None), "slug", "") or "")
    if not user_id or not toolkit_slug:
        return ""
    response = client.tools.get(user_id=user_id, toolkits=[toolkit_slug], limit=100)
    for item in getattr(response, "items", []) or []:
        slug = str(_value(item, "slug", "") or "")
        description = " ".join(
            [
                slug.lower(),
                str(_value(item, "name", "") or "").lower(),
                str(_value(item, "description", "") or "").lower(),
                str(_value(item, "human_description", "") or "").lower(),
            ]
        )
        if ("instagram" in description or "media" in description or "post" in description) and any(word in description for word in ("publish", "create", "post", "upload")):
            return slug
    return ""


def _find_connected_account(items: list[Any], account_name: str) -> Any | None:
    normalized = account_name.strip().lower()
    for item in items:
        alias = str(_value(item, "alias", "") or "").strip().lower()
        status = str(_value(item, "status", "") or "").upper()
        if alias == normalized and status == "ACTIVE":
            return item
    return None


def _value(item: Any, key: str, default: Any = None) -> Any:
    if item is None:
        return default
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def _failed(error: str, *, external_blocker: bool, **extra: Any) -> dict[str, Any]:
    return {
        "status": "failed",
        "would_publish": False,
        "publish_provider": "composio",
        "external_blocker": external_blocker,
        "error": error,
        **extra,
    }


def _load_local_env(project_root: Path) -> None:
    env_path = project_root / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
