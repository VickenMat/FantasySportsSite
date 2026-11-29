import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from codex_provider_usage import ProviderUsageAdapter, sanitize_response
from codex_provider_usage.adapter import ProbeError


RESPONSE = {
    "accountId": "private-account-id",
    "installationId": "private-install-id",
    "ordinaryUsageAllowed": True,
    "rateLimits": {
        "primary": {"usedPercent": 52, "windowDurationMins": 10080, "resetsAt": 1796243107},
        "secondary": None,
        "credits": {"hasCredits": False, "balance": "0", "unlimited": False, "privateId": "never-return"},
        "spendControlReached": False,
        "rateLimitReachedType": None,
    },
    "rateLimitsByLimitId": {
        "codex": {"primary": {"usedPercent": 52, "windowDurationMins": 10080, "resetsAt": 1796243107}, "secondary": None, "limitName": "Private product label"},
        "otherModel": {"primary": {"usedPercent": 25, "windowDurationMins": 60, "resetsAt": 1796243107}, "secondary": {"usedPercent": 10, "windowDurationMins": 10080, "resetsAt": 1796243107}},
    },
    "rateLimitResetCredits": {"availableCount": 1, "resetCreditId": "never-return"},
}


def fake_executable(folder: Path, result: dict | None = RESPONSE, *, mode: str = "normal") -> str:
    script = folder / "fake-codex"
    payload = json.dumps(result)
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json,os,sys,time\n"
        "assert sys.argv[1:] == ['app-server','--listen','stdio://']\n"
        "first=json.loads(sys.stdin.readline())\n"
        "assert first['method']=='initialize' and first['id']==1\n"
        + ("time.sleep(5)\n" if mode == "hang" else "")
        + ("sys.stdout.write('bad json\\n');sys.stdout.flush();sys.exit(0)\n" if mode == "malformed" else "")
        + "sys.stdout.write(json.dumps({'id':1,'result':{}})+'\\n');sys.stdout.flush()\n"
        "assert json.loads(sys.stdin.readline())['method']=='initialized'\n"
        "assert json.loads(sys.stdin.readline())['method']=='account/rateLimits/read'\n"
        + ("sys.stdout.write(json.dumps({'id':2,'error':{'code':401,'message':'authentication expired'}})+'\\n')\n" if mode == "auth" else f"sys.stdout.write(json.dumps({{'id':2,'result':json.loads({payload!r})}})+'\\n')\n")
        + "sys.stdout.flush()\n"
    )
    script.chmod(0o700)
    return str(script)


class AdapterTests(unittest.TestCase):
    def test_sanitizes_windows_credits_and_additional_limits(self):
        result = sanitize_response(RESPONSE, observed_at=dt.datetime(2026, 11, 29, tzinfo=dt.timezone.utc))
        self.assertEqual(result["primary"]["remainingPercent"], 48)
        self.assertIsNone(result["secondary"])
        self.assertEqual(result["credits"]["balance"], "0")
        self.assertEqual(result["freeResetAvailableCount"], 1)
        self.assertEqual([x["limitId"] for x in result["limitsById"]], ["codex", "otherModel"])
        self.assertEqual(result["limitsById"][1]["secondary"]["remainingPercent"], 90)
        rendered = json.dumps(result)
        for private in ("private-account-id", "private-install-id", "never-return", "Private product label"):
            self.assertNotIn(private, rendered)

    def test_live_protocol_shape_and_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = fake_executable(Path(temporary))
            adapter = ProviderUsageAdapter(path, max_attempts=1)
            with patch.dict(os.environ, {"OPENAI_API_KEY": "private-key"}):
                first = adapter.read()
            self.assertTrue(first["available"])
            self.assertFalse(first["observation"]["cacheHit"])
            second = adapter.read()
            self.assertTrue(second["observation"]["cacheHit"])
            self.assertNotIn("private-key", json.dumps(second))

    def test_malformed_response_and_unavailable_executable(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = fake_executable(Path(temporary), mode="malformed")
            self.assertEqual(ProviderUsageAdapter(path, max_attempts=1).read()["observation"]["refreshError"], "MALFORMED_RESPONSE")
        self.assertEqual(ProviderUsageAdapter("/nonexistent/codex", max_attempts=1).read()["observation"]["refreshError"], "PROVIDER_UNAVAILABLE")
        with self.assertRaises(ValueError):
            sanitize_response({"ordinaryUsageAllowed": True, "rateLimits": {"primary": {"usedPercent": "52"}}})
        with self.assertRaises(ValueError):
            sanitize_response({"ordinaryUsageAllowed": True, "rateLimits": {"primary": {"usedPercent": 52}, "secondary": {"usedPercent": "bad"}}})

    def test_expired_authentication_has_no_retry_and_stale_cache_is_labeled(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = fake_executable(Path(temporary), mode="auth")
            failed = ProviderUsageAdapter(path, max_attempts=3).read()
            self.assertEqual(failed["observation"]["refreshError"], "AUTHENTICATION_EXPIRED")
        class Changing(ProviderUsageAdapter):
            def __init__(self):
                super().__init__("unused", max_attempts=1, cache_ttl_seconds=0)
                self.calls = 0
            def _probe(self):
                self.calls += 1
                if self.calls == 1:
                    return RESPONSE
                raise ProbeError("PROVIDER_UNAVAILABLE")
        adapter = Changing()
        adapter.read()
        stale = adapter.read(force=True)
        self.assertTrue(stale["observation"]["stale"])
        self.assertFalse(stale["available"])
        self.assertEqual(stale["observation"]["refreshError"], "PROVIDER_UNAVAILABLE")
        self.assertEqual(stale["primary"]["usedPercent"], 52)

    def test_timeout_terminates_process(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = fake_executable(Path(temporary), mode="hang")
            result = ProviderUsageAdapter(path, max_attempts=1, timeout_seconds=0.2).read()
            self.assertEqual(result["observation"]["refreshError"], "PROBE_TIMEOUT")

    def test_transient_retry_is_bounded_and_auth_failure_does_not_retry(self):
        class Flaky(ProviderUsageAdapter):
            def __init__(self, failure):
                super().__init__("unused", max_attempts=2)
                self.failure = failure
                self.calls = 0
            def _probe(self):
                self.calls += 1
                if self.calls == 1:
                    raise ProbeError(self.failure)
                return RESPONSE
        transient = Flaky("PROVIDER_UNAVAILABLE")
        self.assertTrue(transient.read()["available"])
        self.assertEqual(transient.calls, 2)
        auth = Flaky("AUTHENTICATION_EXPIRED")
        self.assertFalse(auth.read()["available"])
        self.assertEqual(auth.calls, 1)


if __name__ == "__main__":
    unittest.main()
