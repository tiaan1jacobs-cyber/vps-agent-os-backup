import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

from trulyblue_os.dave_composio import build_composio_publish_request, execute_composio_publish
from trulyblue_os.dave_meta import build_meta_publish_payloads


PUBLISH_QUEUE = [
    {
        "asset_name": "SaharaSide.jpg",
        "workflow_id": "wf-123",
        "platform": "instagram",
        "publish_mode": "live",
        "publish_provider": "composio",
        "posting_window": "18:00",
        "post_type": "feed_or_story",
        "media_path": "/tmp/sahara-reel.mp4",
        "payload": {
            "caption": "Bright day out? Let your frames do more.\n\nOutdoor glare post.\n\nChoose your sunny-day pair.\n\n#TrulyBlue #Sunglasses",
            "cover_text": "SUN READY",
            "generation_mode": "existing_asset",
            "media_path": "/tmp/sahara-reel.mp4",
            "source_image_path": "/tmp/sahara-feed.jpg",
            "source_video_path": "/tmp/sahara-reel.mp4",
        },
    }
]


def test_build_composio_publish_request_uses_media_and_caption():
    meta_payload = build_meta_publish_payloads(PUBLISH_QUEUE, ig_user_id="12345")[0]

    request = build_composio_publish_request(meta_payload, account_name="TrulyBlueLive", tool_slug="INSTAGRAM_CREATE_POST")

    assert request["account_name"] == "TrulyBlueLive"
    assert request["tool_slug"] == "INSTAGRAM_CREATE_POST"
    assert request["arguments"]["caption"].startswith("Bright day out?")
    assert request["arguments"]["media_path"] == "/tmp/sahara-reel.mp4"



def test_execute_composio_publish_returns_external_blocker_when_api_key_missing():
    meta_payload = build_meta_publish_payloads(PUBLISH_QUEUE, ig_user_id="12345")[0]
    request = build_composio_publish_request(meta_payload, account_name="TrulyBlueLive", tool_slug="INSTAGRAM_CREATE_POST")

    result = execute_composio_publish(request, api_key="")

    assert result["status"] == "failed"
    assert result["external_blocker"] is True
    assert "api key" in result["error"].lower()



def test_execute_composio_publish_uses_connected_account_and_returns_post_id():
    meta_payload = build_meta_publish_payloads(PUBLISH_QUEUE, ig_user_id="12345")[0]
    request = build_composio_publish_request(meta_payload, account_name="TrulyBlueLive", tool_slug="INSTAGRAM_CREATE_POST")

    class FakeClient:
        def __init__(self):
            self.connected_accounts = SimpleNamespace(
                list=lambda: SimpleNamespace(
                    items=[
                        SimpleNamespace(
                            id="acc-1",
                            alias="TrulyBlueLive",
                            user_id="user-1",
                            toolkit=SimpleNamespace(slug="instagram"),
                            status="ACTIVE",
                        )
                    ]
                )
            )
            self.tools = SimpleNamespace(
                get=lambda *args, **kwargs: SimpleNamespace(items=[]),
                execute=lambda **kwargs: SimpleNamespace(successful=True, data={"id": "post-123"}, error=None),
            )

    result = execute_composio_publish(request, api_key="valid-test-key", client_factory=lambda _: FakeClient())

    assert result["status"] == "posted"
    assert result["publish_provider"] == "composio"
    assert result["remote_post_id"] == "post-123"


def test_execute_composio_publish_can_use_cli_two_step_publish():
    meta_payload = build_meta_publish_payloads(PUBLISH_QUEUE, ig_user_id="12345")[0]
    request = build_composio_publish_request(meta_payload, account_name="TrulyBlueLive")
    request.update(
        {
            "expected_instagram_username": "truly_group_south_africa",
            "expected_instagram_user_id": "12345",
        }
    )
    calls = []

    def fake_runner(command, *, capture_output, text, check, cwd):
        calls.append(command)
        if command[2] == "INSTAGRAM_GET_USER_INFO":
            return subprocess.CompletedProcess(
                command,
                0,
                stdout=json.dumps({"successful": True, "data": {"id": "12345", "username": "truly_group_south_africa"}}),
                stderr="",
            )
        if command[2] == "INSTAGRAM_POST_IG_USER_MEDIA":
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"id": "creation-123"}}), stderr="")
        if command[2] == "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH":
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"id": "ig-post-123"}}), stderr="")
        raise AssertionError(command)

    result = execute_composio_publish(request, cli_runner=fake_runner)

    assert result["status"] == "posted"
    assert result["publish_provider"] == "composio"
    assert result["remote_post_id"] == "ig-post-123"
    assert result["creation_id"] == "creation-123"
    assert Path(calls[0][0]).name == "composio"
    assert calls[0][1:3] == ["execute", "INSTAGRAM_GET_USER_INFO"]
    assert Path(calls[1][0]).name == "composio"
    assert calls[1][1:3] == ["execute", "INSTAGRAM_POST_IG_USER_MEDIA"]
    assert Path(calls[2][0]).name == "composio"
    assert calls[2][1:3] == ["execute", "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH"]
    create_payload = json.loads(calls[1][-1])
    assert create_payload["video_file"] == "/tmp/sahara-reel.mp4"
    assert create_payload["media_type"] == "REELS"
    assert json.loads(calls[2][-1])["creation_id"] == "creation-123"


def test_cli_live_publish_verifies_and_pins_the_verified_instagram_account():
    meta_payload = build_meta_publish_payloads(PUBLISH_QUEUE, ig_user_id="26926296510378454")[0]
    request = build_composio_publish_request(meta_payload, account_name="TrulyBlueLive")
    request.update(
        {
            "expected_instagram_username": "truly_group_south_africa",
            "expected_instagram_user_id": "26926296510378454",
        }
    )
    calls = []

    def fake_runner(command, *, capture_output, text, check, cwd):
        calls.append(command)
        assert "--account" in command
        assert command[command.index("--account") + 1] == "TrulyBlueLive"
        if command[2] == "INSTAGRAM_GET_USER_INFO":
            return subprocess.CompletedProcess(
                command,
                0,
                stdout=json.dumps({"successful": True, "data": {"id": "26926296510378454", "username": "truly_group_south_africa"}}),
                stderr="",
            )
        if command[2] == "INSTAGRAM_POST_IG_USER_MEDIA":
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"id": "creation-123"}}), stderr="")
        if command[2] == "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH":
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"id": "ig-post-123"}}), stderr="")
        raise AssertionError(command)

    result = execute_composio_publish(request, cli_runner=fake_runner)

    assert result["status"] == "posted"
    assert [call[2] for call in calls] == [
        "INSTAGRAM_GET_USER_INFO",
        "INSTAGRAM_POST_IG_USER_MEDIA",
        "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH",
    ]
