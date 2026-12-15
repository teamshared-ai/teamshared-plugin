#!/usr/bin/env python3
"""Unit tests for Codex TeamShared hooks. No network."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import capture  # noqa: E402

REQUIRED_HOOKS = {
    "SessionStart",
    "UserPromptSubmit",
    "Stop",
    "SessionEnd",
    "PostToolUse",
    "PreCompact",
}

CLAUDE_ONLY = {"StopFailure", "PostToolUseFailure"}
CURSOR_ONLY = {
    "sessionStart",
    "beforeSubmitPrompt",
    "afterAgentResponse",
    "stop",
    "sessionEnd",
    "postToolUse",
    "preCompact",
}


class StripSecretsTests(unittest.TestCase):
    def test_strips_tsk_and_bearer_and_url_password(self) -> None:
        raw = (
            "cmd tsk_abcDEF12345678 Authorization: Bearer supersecret "
            "https://user:hunter2@example.com/x sk-abcdefghijklmnopqrstuvwxyz "
            "api_key=shh-now ghp_abcdefghijklmnopqrstuvwxyz"
        )
        cleaned = capture.strip_secrets(raw)
        self.assertNotIn("tsk_abcDEF12345678", cleaned)
        self.assertNotIn("supersecret", cleaned)
        self.assertNotIn("hunter2", cleaned)
        self.assertNotIn("sk-abcdefghijklmnopqrstuvwxyz", cleaned)
        self.assertNotIn("shh-now", cleaned)
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz", cleaned)
        self.assertIn("[redacted]", cleaned)


class FailedToolTests(unittest.TestCase):
    def test_captures_failed_bash_from_official_payload(self) -> None:
        payload = {
            "hook_event_name": "PostToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": "npm test -- --runInBand"},
            "tool_response": {"exit_code": 1, "stderr": "FAIL src/add.test.ts\nExpected 2, got 3\n"},
        }
        self.assertTrue(capture.is_shell_tool(payload))
        self.assertTrue(capture.tool_failed(payload))
        fact = capture.failed_tool_fact(payload)
        self.assertIn("npm test", fact)
        self.assertIn("exit 1", fact)
        self.assertIn("Expected 2, got 3", fact)
        self.assertTrue(fact.startswith("Codex PostToolUse:"))
        self.assertLess(len(fact), 1200)

    def test_skips_successful_bash(self) -> None:
        payload = {
            "tool_name": "Bash",
            "tool_input": {"command": "ls"},
            "tool_response": {"exit_code": 0, "stdout": "ok\n"},
        }
        self.assertTrue(capture.is_shell_tool(payload))
        self.assertFalse(capture.tool_failed(payload))

    def test_skips_non_shell_tools(self) -> None:
        payload = {
            "tool_name": "apply_patch",
            "tool_input": {"command": "edit"},
            "tool_response": {"exit_code": 1},
        }
        self.assertFalse(capture.is_shell_tool(payload))

    def test_fact_is_short_and_strips_secrets(self) -> None:
        long_log = ("ok\n" * 400) + "Authorization: Bearer leaked-token-value\nboom\n"
        payload = {
            "tool_name": "Bash",
            "tool_input": {"command": "pytest -q"},
            "error": f"Exit code 1\n{long_log}",
        }
        fact = capture.failed_tool_fact(payload)
        self.assertNotIn("leaked-token-value", fact)
        self.assertIn("[redacted]", fact)
        self.assertLessEqual(len(fact), capture.MAX_FACT_CHARS)
        self.assertTrue(fact.startswith("Codex PostToolUse:"))


class PreCompactTests(unittest.TestCase):
    def test_short_summary(self) -> None:
        payload = {"trigger": "auto", "custom_instructions": None}
        summary = capture.precompact_summary(payload)
        self.assertIn("PreCompact", summary)
        self.assertIn("auto", summary)
        self.assertLess(len(summary), 400)


class ConversationMappingTests(unittest.TestCase):
    def test_conversation_id_from_codex_session(self) -> None:
        self.assertEqual(capture.conversation_id({"session_id": "thr_123"}), "thr_123")
        self.assertEqual(capture.session_topic("thr_123"), "codex:thr_123")
        self.assertEqual(capture.session_topic(None), "codex")

    def test_maps_conversation_to_teamshared_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            payload = {"session_id": "thr_abc", "cwd": str(Path.cwd())}
            calls: list[tuple[str, dict]] = []

            def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
                calls.append((name, arguments))
                return {"session_id": "ts-sess-1"}

            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        sid = capture.ensure_session(payload, fresh=True, token="tsk_testtoken")
                self.assertEqual(sid, "ts-sess-1")
                self.assertEqual(calls[0][0], "memory_session_ensure")
                self.assertEqual(calls[0][1]["topic"], "codex:thr_abc")
                self.assertTrue(calls[0][1]["fresh"])
                self.assertEqual(capture.mapped_session_id("thr_abc"), "ts-sess-1")

                calls.clear()
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    again = capture.ensure_session(payload, fresh=True, token="tsk_testtoken")
                self.assertEqual(again, "ts-sess-1")
                self.assertFalse(calls[0][1]["fresh"])


class TurnCaptureTests(unittest.TestCase):
    def test_user_prompt_redacts_secrets(self) -> None:
        text = capture.user_prompt_text(
            {"prompt": "deploy with Bearer leaked-token-value please"}
        )
        self.assertNotIn("leaked-token-value", text)
        self.assertIn("[redacted]", text)

    def test_assistant_prefers_last_assistant_message(self) -> None:
        text = capture.assistant_response_text(
            {"last_assistant_message": "hello tsk_abcDEF12345678"}
        )
        self.assertIn("hello", text)
        self.assertNotIn("tsk_abcDEF12345678", text)

    def test_user_prompt_submit_ensures_with_user(self) -> None:
        calls: list[tuple[str, dict]] = []

        def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
            calls.append((name, arguments))
            return {"session_id": "sess-1"}

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            payload = {
                "session_id": "thr_9",
                "prompt": "fix the flaky test tsk_abcDEF12345678",
                "cwd": str(Path.cwd()),
            }
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        extra = capture.handle_user_prompt_submit(payload)
        self.assertEqual(extra, {})
        self.assertEqual(calls[0][0], "memory_session_ensure")
        self.assertIn("fix the flaky test", calls[0][1]["user"])
        self.assertNotIn("tsk_abcDEF12345678", calls[0][1]["user"])
        self.assertFalse(calls[0][1]["fresh"])
        self.assertEqual(calls[0][1]["topic"], "codex:thr_9")
        self.assertNotIn("auto_recall", calls[0][1])

    def test_stop_appends_assistant(self) -> None:
        calls: list[tuple[str, dict]] = []

        def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
            calls.append((name, arguments))
            if name == "memory_session_ensure":
                return {"session_id": "sess-1"}
            return {"session_id": "sess-1", "turn_count": 2}

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            payload = {
                "session_id": "thr_9",
                "last_assistant_message": "I patched the test. Bearer leaked-token-value",
                "cwd": str(Path.cwd()),
            }
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        extra = capture.handle_stop(payload)
        self.assertEqual(extra, {})
        names = [name for name, _ in calls]
        self.assertIn("memory_session_append", names)
        append = next(args for name, args in calls if name == "memory_session_append")
        self.assertEqual(append["role"], "assistant")
        self.assertIn("I patched the test", append["content"])
        self.assertNotIn("leaked-token-value", append["content"])

    def test_session_start_injects_protocol_and_ensures(self) -> None:
        calls: list[tuple[str, dict]] = []

        def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
            calls.append((name, arguments))
            return {"session_id": "ts-1"}

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        extra = capture.handle_session_start(
                            {
                                "session_id": "thr_new",
                                "source": "startup",
                                "cwd": str(Path.cwd()),
                            }
                        )
        output = extra["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "SessionStart")
        self.assertIn("1.32.0", output["additionalContext"])
        self.assertIn("memory_changes_since", output["additionalContext"])
        self.assertIn("memory_session_ensure", output["additionalContext"])
        self.assertIn("work_id", output["additionalContext"])
        self.assertIn("OAuth", output["additionalContext"])
        self.assertIn("no `StopFailure`", output["additionalContext"])
        self.assertTrue(calls[0][1]["fresh"])
        self.assertTrue(calls[0][1]["auto_recall"])
        self.assertNotIn("user", calls[0][1])
        self.assertLess(len(output["additionalContext"]), 10000)

    def test_session_start_passes_title_and_prompt_anchors(self) -> None:
        calls: list[tuple[str, dict]] = []

        def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
            calls.append((name, arguments))
            return {"session_id": "ts-anchor"}

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        capture.handle_session_start(
                            {
                                "session_id": "thr_anchor",
                                "source": "startup",
                                "title": "Fix ranking",
                                "prompt": "why is RRF wrong in recall",
                                "cwd": str(Path.cwd()),
                            }
                        )
        self.assertTrue(calls[0][1]["auto_recall"])
        self.assertEqual(calls[0][1]["topic"], "Fix ranking")
        self.assertIn("why is RRF wrong", calls[0][1]["user"])

    def test_session_start_folds_auto_recall_hits(self) -> None:
        body = "ranking uses RRF then repo boost. " + ("x" * 4000)

        def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
            return {
                "session_id": "ts-recall",
                "auto_recall": {
                    "skipped": False,
                    "records": [
                        {"subject": "retrieval", "content": body},
                    ],
                },
            }

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        extra = capture.handle_session_start(
                            {
                                "session_id": "thr_recall",
                                "source": "startup",
                                "title": "retrieval",
                                "cwd": str(Path.cwd()),
                            }
                        )
        ctx = extra["hookSpecificOutput"]["additionalContext"]
        self.assertIn("1.32.0", ctx)
        self.assertIn("## Recalled", ctx)
        self.assertIn("retrieval", ctx)
        self.assertIn("RRF", ctx)
        self.assertNotIn("x" * 500, ctx)
        self.assertLess(len(ctx), 10000)

    def test_auto_recall_hits_key_and_skipped(self) -> None:
        self.assertIn(
            "compact hit",
            capture.format_auto_recall_hits(
                {"auto_recall": {"hits": [{"content": "compact hit"}]}}
            ),
        )
        self.assertEqual(
            capture.format_auto_recall_hits(
                {"auto_recall": {"skipped": True, "records": [{"content": "nope"}]}}
            ),
            "",
        )
        self.assertEqual(capture.format_auto_recall_hits({"session_id": "old"}), "")

    def test_auto_recall_hits_with_ids_get_tag_and_footer(self) -> None:
        first = "3f2a9c1e-7b4d-4e6a-9c1f-0a1b2c3d4e5f"
        second = "9d8c7b6a-5f4e-4d3c-8b2a-1f0e9d8c7b6a"
        out = capture.format_auto_recall_hits(
            {
                "auto_recall": {
                    "records": [
                        {"id": first, "subject": "ranking", "content": "RRF then repo boost"},
                        {"memory_id": second, "content": "use memory_get for detail"},
                    ]
                }
            }
        )
        self.assertEqual(
            out,
            "## Recalled\n"
            f"- [m:{first}] ranking: RRF then repo boost\n"
            f"- [m:{second}] use memory_get for detail\n"
            f"Full text: memory_get(ids=[{first}, {second}])",
        )

    def test_auto_recall_hits_without_ids_unchanged(self) -> None:
        out = capture.format_auto_recall_hits(
            {
                "auto_recall": {
                    "records": [
                        {"subject": "ranking", "content": "RRF then repo boost"},
                        {"content": "second hit"},
                        {"id": "", "content": "blank id"},
                        {"id": "bad id]\nwith junk", "content": "unsafe id"},
                    ]
                }
            }
        )
        self.assertEqual(
            out,
            "## Recalled\n"
            "- ranking: RRF then repo boost\n"
            "- second hit\n"
            "- blank id\n"
            "- unsafe id",
        )
        self.assertNotIn("memory_get", out)

    def test_auto_recall_mixed_ids_footer_lists_only_tagged(self) -> None:
        mid = "3f2a9c1e-7b4d-4e6a-9c1f-0a1b2c3d4e5f"
        out = capture.format_auto_recall_hits(
            {
                "auto_recall": {
                    "records": [
                        {"content": "no id here"},
                        {"id": mid, "content": "has id"},
                    ]
                }
            }
        )
        self.assertIn("- no id here\n", out)
        self.assertIn(f"- [m:{mid}] has id\n", out)
        self.assertTrue(out.endswith(f"Full text: memory_get(ids=[{mid}])"))

    def test_auto_recall_long_line_keeps_tag_within_line_cap(self) -> None:
        mid = "3f2a9c1e-7b4d-4e6a-9c1f-0a1b2c3d4e5f"
        out = capture.format_auto_recall_hits(
            {"auto_recall": {"records": [{"id": mid, "content": "y" * 1000}]}}
        )
        line = out.splitlines()[1]
        self.assertTrue(line.startswith(f"- [m:{mid}] "))
        self.assertLessEqual(len(line), capture.MAX_AUTO_RECALL_LINE_CHARS)
        self.assertTrue(line.endswith("\u2026"))

    def test_auto_recall_block_cap_with_ids_drops_lowest_ranked_hits(self) -> None:
        ids = [f"{n:08x}-7b4d-4e6a-9c1f-0a1b2c3d4e5f" for n in range(1, 6)]
        out = capture.format_auto_recall_hits(
            {
                "auto_recall": {
                    "records": [
                        {"id": mid, "subject": f"hit{n}", "content": "z" * 400}
                        for n, mid in enumerate(ids)
                    ]
                }
            }
        )
        self.assertLessEqual(len(out), capture.MAX_AUTO_RECALL_BLOCK_CHARS)
        self.assertTrue(out.startswith("## Recalled\n"))
        shown = [mid for mid in ids if f"[m:{mid}]" in out]
        self.assertGreaterEqual(len(shown), 1)
        self.assertLess(len(shown), len(ids))
        self.assertEqual(shown, ids[: len(shown)])
        footer = out.splitlines()[-1]
        self.assertEqual(
            footer, "Full text: memory_get(ids=[" + ", ".join(shown) + "])"
        )
        for line in out.splitlines()[1:-1]:
            self.assertLessEqual(len(line), capture.MAX_AUTO_RECALL_LINE_CHARS)

    def test_auto_recall_ids_keep_secret_stripping(self) -> None:
        mid = "3f2a9c1e-7b4d-4e6a-9c1f-0a1b2c3d4e5f"
        out = capture.format_auto_recall_hits(
            {
                "auto_recall": {
                    "records": [
                        {"id": mid, "content": "token tsk_abcdefghijklmnopqrstuvwxyz012345 leaked"}
                    ]
                }
            }
        )
        self.assertNotIn("tsk_abcdefghijklmnopqrstuvwxyz012345", out)
        self.assertIn(f"[m:{mid}]", out)

    def test_session_start_resume_is_not_fresh(self) -> None:
        calls: list[tuple[str, dict]] = []

        def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
            calls.append((name, arguments))
            return {"session_id": "ts-1"}

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        capture.handle_session_start(
                            {
                                "session_id": "thr_resume",
                                "source": "resume",
                                "cwd": str(Path.cwd()),
                            }
                        )
        self.assertFalse(calls[0][1]["fresh"])
        self.assertTrue(calls[0][1]["auto_recall"])

    def test_session_end_closes_and_distills(self) -> None:
        calls: list[tuple[str, dict]] = []

        def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
            calls.append((name, arguments))
            return {"session_id": "sess-1"}

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            cache.write_text(json.dumps({"conversations": {"thr_9": {"session_id": "sess-1"}}}))
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        capture.handle_session_end(
                            {
                                "session_id": "thr_9",
                                "reason": "other",
                                "cwd": str(Path.cwd()),
                            }
                        )
                self.assertIsNone(capture.mapped_session_id("thr_9"))
        names = [name for name, _ in calls]
        self.assertIn("memory_session_close", names)
        close = next(args for name, args in calls if name == "memory_session_close")
        self.assertEqual(close["session_id"], "sess-1")
        self.assertTrue(close["distill"])


class IngestTests(unittest.TestCase):
    def test_ingest_uses_ensure_then_commit(self) -> None:
        calls: list[tuple[str, dict]] = []

        def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
            calls.append((name, arguments))
            if name == "memory_session_ensure":
                return {"session_id": "sess-1"}
            return {"session_id": "sess-1", "turn_count": 2}

        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                        ok = capture.ingest(
                            "Codex PostToolUse: `npm test` exit 1.",
                            fact="Codex PostToolUse: `npm test` exit 1.\nFAIL",
                            payload={"cwd": str(Path.cwd()), "session_id": "thr_tool"},
                            token="tsk_testtoken",
                        )
        self.assertTrue(ok)
        names = [name for name, _ in calls]
        self.assertEqual(names, ["memory_session_ensure", "context_commit"])
        commit = calls[1][1]
        self.assertEqual(commit["facts"][0]["kind"], "event")
        self.assertIn("codex", commit["facts"][0]["tags"])
        self.assertNotIn("tsk_", json.dumps(commit))

    def test_handlers_without_token_do_not_touch_network(self) -> None:
        def boom(*_args, **_kwargs):
            raise AssertionError("network")

        payload = {
            "session_id": "thr_offline",
            "prompt": "hello",
            "last_assistant_message": "world",
            "cwd": str(Path.cwd()),
        }
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "sessions.json"
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "resolve_token", return_value=None):
                    with patch.object(capture.urllib.request, "urlopen", side_effect=boom):
                        self.assertFalse(capture.ensure_session(payload, token=None))
                        extra = capture.handle_session_start(payload)
                        self.assertEqual(
                            extra["hookSpecificOutput"]["hookEventName"],
                            "SessionStart",
                        )
                        self.assertEqual(capture.handle_user_prompt_submit(payload), {})
                        self.assertEqual(capture.handle_stop(payload), {})
                        self.assertEqual(capture.handle_session_end(payload), {})


class TokenResolutionTests(unittest.TestCase):
    def test_oauth_file_store_wins_over_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "codex"
            home.mkdir()
            (home / ".credentials.json").write_text(
                json.dumps(
                    {
                        "teamshared|abc": {
                            "server_name": "teamshared",
                            "server_url": "https://teamshared.com/mcp",
                            "access_token": "oauth-access-token-value",
                        }
                    }
                )
            )
            with patch.dict(
                os.environ,
                {capture.CODEX_HOME_ENV: str(home), "TEAMSHARED_TOKEN": "tsk_fromenv"},
                clear=False,
            ):
                self.assertEqual(capture.resolve_token(), "oauth-access-token-value")

    def test_env_is_last_resort_when_oauth_file_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "empty-codex"
            home.mkdir()
            with patch.dict(
                os.environ,
                {capture.CODEX_HOME_ENV: str(home), "TEAMSHARED_TOKEN": "tsk_fromenv"},
                clear=True,
            ):
                self.assertEqual(capture.resolve_token(), "tsk_fromenv")

    def test_expired_oauth_token_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "codex"
            home.mkdir()
            (home / ".credentials.json").write_text(
                json.dumps(
                    {
                        "teamshared|abc": {
                            "server_name": "teamshared",
                            "server_url": "https://teamshared.com/mcp",
                            "access_token": "expired-oauth-token-value",
                            "expires_at": 1,
                        }
                    }
                )
            )
            with patch.dict(os.environ, {capture.CODEX_HOME_ENV: str(home)}, clear=True):
                self.assertIsNone(capture.resolve_token())

    def test_no_cursor_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "empty-codex"
            home.mkdir()
            with patch.dict(os.environ, {capture.CODEX_HOME_ENV: str(home)}, clear=True):
                self.assertIsNone(capture.resolve_token())
        self.assertFalse(hasattr(capture, "_token_from_cursor_store"))


def _git_repo(body: str | None) -> tuple[tempfile.TemporaryDirectory, Path]:
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    if body is not None:
        path = root / ".teamshared" / "org"
        path.parent.mkdir(parents=True)
        path.write_text(body, encoding="utf-8")
    return tmp, root


class OrgBindingCaptureTests(unittest.TestCase):
    def _ensure_url(self, repo: Path) -> str:
        calls: list[str | None] = []

        def fake_call(
            name: str,
            arguments: dict,
            token: str,
            url: str | None = None,
            timeout: float = 6,
        ):
            calls.append(url)
            return {"session_id": "sess-org"}

        payload = {"session_id": "thr_org", "cwd": str(repo)}
        with tempfile.TemporaryDirectory() as cache_dir:
            cache = Path(cache_dir) / "sessions.json"
            with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
                with patch.object(capture, "mcp_call", side_effect=fake_call):
                    with patch.object(
                        capture, "resolve_token", return_value="tsk_testtoken"
                    ):
                        sid = capture.ensure_session(
                            payload, fresh=True, token="tsk_testtoken"
                        )
        self.assertEqual(sid, "sess-org")
        self.assertEqual(len(calls), 1)
        return calls[0] or ""

    def test_bound_repo_captures_into_org(self) -> None:
        tmp, root = _git_repo('{"v": 1, "slug": "sapien"}')
        with tmp:
            self.assertEqual(
                capture.resolve_mcp_url({"cwd": str(root)}),
                "https://teamshared.com/o/sapien/mcp",
            )
            self.assertEqual(
                self._ensure_url(root), "https://teamshared.com/o/sapien/mcp"
            )

    def test_unbound_repo_captures_into_default_org(self) -> None:
        tmp, root = _git_repo(None)
        with tmp:
            self.assertEqual(
                capture.resolve_mcp_url({"cwd": str(root)}),
                "https://teamshared.com/mcp",
            )
            self.assertEqual(self._ensure_url(root), "https://teamshared.com/mcp")


_ONBOARDING_LOAD = 'memory_playbook_get(name="teamshared.harness-onboarding")'


def _codex_session_start(ensured: dict) -> str:
    def fake_call(name: str, arguments: dict, token: str, url: str = capture.MCP_URL, timeout: float = 6):
        return ensured

    payload = {
        "session_id": "thr_onboard",
        "source": "startup",
        "cwd": str(Path.cwd()),
    }
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp) / "sessions.json"
        with patch.dict(os.environ, {capture.HOOK_CACHE_ENV: str(cache)}, clear=False):
            with patch.object(capture, "mcp_call", side_effect=fake_call):
                with patch.object(capture, "resolve_token", return_value="tsk_testtoken"):
                    extra = capture.handle_session_start(payload)
    return extra["hookSpecificOutput"]["additionalContext"]


class OnboardingPointerTests(unittest.TestCase):
    def test_pointer_present_renders_slug_version_and_load(self) -> None:
        pointer = {
            "slug": "teamshared.harness-onboarding",
            "version": 2,
            "load": _ONBOARDING_LOAD,
            "body_md": "DO_NOT_DUMP " + ("x" * 4000),
        }
        rendered = capture.format_onboarding_pointer({"onboarding": pointer})
        self.assertEqual(
            rendered,
            "## Onboarding\n"
            "teamshared.harness-onboarding v2: "
            + _ONBOARDING_LOAD,
        )
        ctx = _codex_session_start({"session_id": "ts-onboard", "onboarding": pointer})
        self.assertIn(capture.ONBOARDING_INSTRUCTION, ctx)
        self.assertIn(rendered, ctx)
        self.assertNotIn("DO_NOT_DUMP", ctx)
        self.assertLess(len(ctx), 10000)

    def test_pointer_absent_adds_nothing(self) -> None:
        self.assertEqual(capture.format_onboarding_pointer({"session_id": "ts-1"}), "")
        self.assertEqual(capture.format_onboarding_pointer({"onboarding": None}), "")
        ctx = _codex_session_start({"session_id": "ts-1"})
        self.assertEqual(ctx, capture.PROTOCOL_CONTEXT)
        self.assertNotIn("## Onboarding", ctx)
        self.assertLess(len(ctx), 10000)

    def test_malformed_pointer_adds_nothing_and_does_not_raise(self) -> None:
        samples = [
            "teamshared.harness-onboarding",
            ["teamshared.harness-onboarding"],
            {},
            {"slug": "", "version": 1, "load": _ONBOARDING_LOAD},
            {
                "slug": "teamshared.harness-onboarding",
                "version": "2",
                "load": _ONBOARDING_LOAD,
            },
            {
                "slug": "teamshared.harness-onboarding",
                "version": True,
                "load": _ONBOARDING_LOAD,
            },
            {"slug": "teamshared.harness-onboarding", "version": 2},
            {
                "slug": "teamshared.harness-onboarding",
                "version": 2,
                "load": "   ",
            },
        ]
        for sample in samples:
            self.assertEqual(
                capture.format_onboarding_pointer({"onboarding": sample}),
                "",
                sample,
            )
        ctx = _codex_session_start(
            {
                "session_id": "ts-bad",
                "onboarding": {"version": 2, "load": _ONBOARDING_LOAD},
            }
        )
        self.assertEqual(ctx, capture.PROTOCOL_CONTEXT)
        self.assertNotIn("## Onboarding", ctx)


class HooksManifestTests(unittest.TestCase):
    def test_registers_official_codex_events_only(self) -> None:
        hooks = json.loads((HERE / "hooks.json").read_text())
        events = set(hooks["hooks"])
        self.assertEqual(events, REQUIRED_HOOKS)
        self.assertTrue(events.isdisjoint(CLAUDE_ONLY))
        self.assertTrue(events.isdisjoint(CURSOR_ONLY))
        matcher = hooks["hooks"]["PostToolUse"][0]["matcher"]
        self.assertEqual(matcher, "Bash")
        session_end_timeout = hooks["hooks"]["SessionEnd"][0]["hooks"][0]["timeout"]
        self.assertLessEqual(session_end_timeout, 3)
        self.assertNotIn("tsk_", json.dumps(hooks))
        for name in REQUIRED_HOOKS:
            handler = hooks["hooks"][name][0]["hooks"][0]
            self.assertEqual(handler["type"], "command")
            self.assertIn("PLUGIN_ROOT", handler["command"])
            self.assertTrue(handler["command"].endswith(".py"))
        for script in (
            "session_start.py",
            "user_prompt_submit.py",
            "stop.py",
            "session_end.py",
            "post_tool_use.py",
            "pre_compact.py",
        ):
            self.assertTrue((HERE / script).is_file(), script)
        self.assertFalse((HERE / "stop_failure.py").exists())
        self.assertFalse((HERE / "post_tool_use_failure.py").exists())
        self.assertEqual(capture.PROTOCOL_VERSION, "1.32.0")
        self.assertIn("1.32.0", capture.PROTOCOL_CONTEXT)
        self.assertIn(capture.ONBOARDING_INSTRUCTION, capture.PROTOCOL_CONTEXT)
        self.assertIn("memory_changes_since", capture.PROTOCOL_CONTEXT)
        self.assertIn("OAuth", capture.PROTOCOL_CONTEXT)
        self.assertIn("org_list", capture.PROTOCOL_CONTEXT)
        self.assertIn("org_context_get", capture.PROTOCOL_CONTEXT)
        self.assertIn("org_bind", capture.PROTOCOL_CONTEXT)
        self.assertIn("org_unbind", capture.PROTOCOL_CONTEXT)
        self.assertIn("scope=conversation", capture.PROTOCOL_CONTEXT)
        self.assertIn("optional fallback", capture.PROTOCOL_CONTEXT)
        self.assertLess(len(capture.PROTOCOL_CONTEXT), 10000)


if __name__ == "__main__":
    unittest.main()
