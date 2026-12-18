"""Offline tests for the opt-in local-only AI Clinician Summary generator."""

from __future__ import annotations

import io
import json
import socket
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from mental_health_check import ai_summary
from mental_health_check.reports import (
    build_report_data,
    json_from_data,
    markdown_from_data,
    render_report,
    write_report,
)


def local_getaddrinfo(*_args, **_kwargs):
    return [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 1234)),
    ]


def public_getaddrinfo(*_args, **_kwargs):
    return [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 80)),
    ]


def private_getaddrinfo(*_args, **_kwargs):
    return [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.50", 1234)),
    ]


class FakeResponse:
    def __init__(self, payload, *, url: str = "http://localhost:1234/v1/chat/completions"):
        self._body = (
            payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        )
        self._url = url

    def read(self, _limit: int | None = None) -> bytes:
        return self._body

    def geturl(self) -> str:
        return self._url

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_args) -> bool:
        return False


def base_settings(**overrides):
    settings = ai_summary.default_ai_settings()
    settings.update(
        {
            "enabled": True,
            "backend": "lm_studio",
            "base_url": "http://localhost:1234/v1",
            "model": "local-test-model",
            "temperature": 0.1,
            "timeout": 45,
        }
    )
    settings.update(overrides)
    return settings


def valid_ai_payload(**overrides):
    payload = {
        "executive_brief": "Completed PHQ-9 score is 18/27. Safety risk is noted for clinician review.",
        "screening_synthesis": "PHQ-9 18/27 shows a high symptom burden across mood items.",
        "dsm_criteria_alignment": [
            {
                "disorder": "Major Depressive Disorder",
                "endorsed_criteria": ["Criterion A: 6/9"],
                "unmet_or_pending": ["Rule out medical and substance causes"],
                "subtype": "",
                "specifiers": ["with anxious distress"],
                "icd10_code": "F32.9",
            }
        ],
        "differential_and_ruleouts": [
            "Ask about sleep apnea and thyroid disease.",
            "Ask about substance use timing.",
        ],
        "functional_and_contextual_summary": "Work and housing stressor tags frame the current symptoms.",
        "clinician_discussion_questions": [
            "What is the duration of mood change?",
            "How are sleep and energy affected?",
            "Are there substance use or medical contributors?",
            "What supports are available at home?",
            "What safety plan is in place?",
        ],
        "data_gaps_and_limitations": [
            "No collateral informant history is recorded.",
            "No medical labs are recorded.",
        ],
        "cited_metrics": [
            {"label": "PHQ-9 score", "value": "18/27"},
            {"label": "Major Depressive Disorder ICD-10-CM code", "value": "F32.9"},
        ],
    }
    payload.update(overrides)
    return payload


def sample_snapshot():
    return ai_summary.build_clinical_context_snapshot(
        screeners=[
            {
                "instrument_id": "phq9",
                "completed_at": "2026-12-18T10:00:00Z",
                "score": 18,
                "max_score": 27,
                "threshold": 10,
                "at_or_above_threshold": True,
                "severity_label": "moderately high",
                "item_endorsements": [
                    "1. Little interest or pleasure — Nearly every day = 3",
                    "2. Feeling down, depressed, or hopeless — More than half the days = 2",
                    "Total = 18 out of 27.",
                ],
                "subscales": [
                    {"id": "somatic", "name": "Somatic", "score": 6, "max_score": 9, "band": "", "positive": True}
                ],
                "domains": [],
                "flags": ["threshold met"],
                "crisis_triggers": [9],
            },
            {
                "instrument_id": "gad7",
                "completed_at": "2026-12-18T10:05:00Z",
                "score": 17,
                "max_score": 21,
                "threshold": 10,
                "at_or_above_threshold": True,
                "item_endorsements": ["6. Irritable — Nearly every day = 3"],
                "subscales": [],
                "domains": [],
                "flags": [],
                "crisis_triggers": [],
            },
            {
                "instrument_id": "pcl5",
                "completed_at": "2026-12-18T10:08:00Z",
                "score": 48,
                "max_score": 80,
                "threshold": 31,
                "at_or_above_threshold": True,
                "subscales": [{"id": "cluster_d", "name": "Cluster D", "score": 7, "max_score": 20, "positive": True}],
                "domains": [],
                "flags": [],
                "crisis_triggers": [],
            },
            {
                "instrument_id": "dsm_level1",
                "completed_at": "2026-12-18T10:10:00Z",
                "score": 24,
                "max_score": 92,
                "threshold": 2,
                "at_or_above_threshold": True,
                "subscales": [],
                "domains": [],
                "flags": [],
                "crisis_triggers": [],
            },
            {
                "instrument_id": "whodas12",
                "completed_at": "2026-12-18T10:12:00Z",
                "score": 42,
                "max_score": 100,
                "threshold": 25,
                "at_or_above_threshold": True,
                "subscales": [],
                "domains": [{"id": "life_activities", "name": "Life activities", "score": 50, "max_score": 100, "band": "", "positive": True}],
                "flags": [],
                "crisis_triggers": [],
            },
        ],
        cross_cutting={
            "answered": 26,
            "total": 26,
            "acute_risk": True,
            "risk_domains": ["suicidal_ideation"],
            "elevated_domains": ["depression", "anxiety", "sleep"],
            "domains": [
                {"id": "depression", "name": "Depression", "score": 6, "max_score": 8, "elevated": True, "risk": False},
                {"id": "sleep", "name": "Sleep", "score": 4, "max_score": 8, "elevated": True, "risk": False},
            ],
        },
        whodas={
            "score_100": 42,
            "raw_score": 20,
            "raw_max": 48,
            "threshold": 25,
            "impaired": True,
            "domain_scores": {"cognition": 33, "mobility": 25, "life_activities": 50},
        },
        stressors=["occupational", "housing"],
        cultural_context={"idioms": "heaviness in the chest", "supports": "family and faith group"},
        notes="Worse after shift change.",
        dsm_entries=[
            {
                "disorder_id": "mdd",
                "disorder_name": "Major Depressive Disorder",
                "status": "meets_threshold",
                "provisional": True,
                "modifier": "provisional",
                "subtype_id": None,
                "subtype_name": "",
                "specifiers": {"severity": ["moderate"], "course": ["with anxious distress"]},
                "active_specifiers": ["with anxious distress"],
                "icd10_code": "F32.9",
                "icd10_base_code": "F32.9",
                "icd10_notes": "Code by episode severity.",
                "criteria": [
                    {
                        "id": "A",
                        "label": "Depressed mood or anhedonia plus other symptoms",
                        "status": "met",
                        "detail": "6/9 checked; need 5",
                        "met_count": 6,
                        "min_count": 5,
                        "checked_count": 6,
                        "total_count": 9,
                    },
                    {
                        "id": "B",
                        "label": "Distress or impairment",
                        "status": "met",
                        "detail": "impairment confirmed",
                        "met_count": None,
                        "min_count": None,
                        "checked_count": None,
                        "total_count": None,
                    },
                    {
                        "id": "C",
                        "label": "Rule out substances or medical condition",
                        "status": "unchecked",
                        "detail": "rule-outs not yet reviewed",
                        "met_count": None,
                        "min_count": None,
                        "checked_count": None,
                        "total_count": None,
                    },
                ],
                "differential_questions": [
                    "Compare Major Depressive Disorder with Bipolar II Disorder: ask about past elevated mood."
                ],
                "risk_note": "Ask directly about safety.",
            }
        ],
        crisis_flags=["An acute safety item was endorsed on the screening screen."],
        trends=[
            {
                "instrument_id": "phq9",
                "acronym": "PHQ-9",
                "prior_score": 14,
                "current_score": 18,
                "delta": 4,
                "direction": "up",
            }
        ],
        include_longitudinal=True,
    )


class EndpointGuardTests(unittest.TestCase):
    def test_loopback_literal_and_localhost_allowed_by_default(self) -> None:
        for url in (
            "http://127.0.0.1:1234/v1",
            "http://[::1]:11434",
            "http://localhost:1234/v1",
            "http://LOCALHOST:11434/api",
            "https://127.0.0.1:8443/v1",
        ):
            with self.subTest(url=url):
                with mock.patch.object(ai_summary.socket, "getaddrinfo", local_getaddrinfo):
                    self.assertEqual(ai_summary.validate_endpoint(url), url)

    def test_private_lan_and_tailscale_need_explicit_opt_in(self) -> None:
        for url in (
            "http://10.0.0.5:1234/v1",
            "http://172.16.4.9:8080/v1",
            "http://172.31.255.10:1234/v1",
            "http://192.168.1.20:1234/v1",
            "http://100.64.0.1:8080/v1",
            "http://100.127.255.254:11434",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ai_summary.EndpointRejectedError):
                    ai_summary.validate_endpoint(url)
                self.assertTrue(
                    ai_summary.validate_endpoint(url, allow_private_lan=True)
                )

    def test_public_ip_and_routable_ranges_always_rejected(self) -> None:
        for url in (
            "http://8.8.8.8:1234/v1",
            "https://1.1.1.1/v1",
            "http://172.32.0.1:1234/v1",
            "http://100.128.0.1:1234/v1",
            "http://192.169.1.1:1234/v1",
            "http://169.254.1.1:1234/v1",
            "http://[2001:4860:4860::8888]:11434",
        ):
            with self.subTest(url=url):
                for allow in (False, True):
                    with self.assertRaises(ai_summary.EndpointRejectedError):
                        ai_summary.validate_endpoint(url, allow_private_lan=allow)

    def test_external_domain_resolving_to_public_ip_is_rejected(self) -> None:
        with mock.patch.object(ai_summary.socket, "getaddrinfo", public_getaddrinfo):
            for allow in (False, True):
                with self.assertRaises(ai_summary.EndpointRejectedError):
                    ai_summary.validate_endpoint(
                        "http://example.com:1234/v1", allow_private_lan=allow
                    )

    def test_domain_resolving_to_private_ip_needs_opt_in(self) -> None:
        with mock.patch.object(ai_summary.socket, "getaddrinfo", private_getaddrinfo):
            with self.assertRaises(ai_summary.EndpointRejectedError):
                ai_summary.validate_endpoint("http://my-box.local:1234/v1")
            self.assertEqual(
                ai_summary.validate_endpoint(
                    "http://my-box.local:1234/v1", allow_private_lan=True
                ),
                "http://my-box.local:1234/v1",
            )

    def test_mixed_public_and_private_dns_answers_rejected(self) -> None:
        def mixed(*_args, **_kwargs):
            return [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 1234)),
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 1234)),
            ]

        with mock.patch.object(ai_summary.socket, "getaddrinfo", mixed):
            with self.assertRaises(ai_summary.EndpointRejectedError):
                ai_summary.validate_endpoint(
                    "http://localhost:1234/v1", allow_private_lan=True
                )

    def test_rejects_bad_scheme_credentials_newlines_and_dns_failure(self) -> None:
        for url in (
            "",
            "file:///etc/passwd",
            "ftp://localhost/model",
            "http://user:pass@localhost:1234/v1",
            "http://localhost:1234/v1\nhttp://example.com",
            "http://localhost:notaport/v1",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ai_summary.EndpointRejectedError):
                    ai_summary.validate_endpoint(url)
        with mock.patch.object(
            ai_summary.socket, "getaddrinfo", side_effect=socket.gaierror("no host")
        ):
            with self.assertRaises(ai_summary.EndpointRejectedError):
                ai_summary.validate_endpoint("http://missing-host.invalid:1234/v1")

    def test_disabled_default_makes_zero_network_calls(self) -> None:
        attempts: list[str] = []

        def blocked(name: str):
            def fail(*_args, **_kwargs):
                attempts.append(name)
                raise AssertionError(f"unexpected network call: {name}")
            return fail

        settings = ai_summary.default_ai_settings()
        self.assertFalse(settings["enabled"])
        with (
            mock.patch.object(socket, "socket", blocked("socket")),
            mock.patch.object(socket, "create_connection", blocked("create_connection")),
            mock.patch.object(socket, "getaddrinfo", blocked("getaddrinfo")),
            mock.patch.object(urllib.request, "urlopen", blocked("urlopen")),
        ):
            with self.assertRaises(ai_summary.AIDisabledError):
                ai_summary.detect_models(settings)
            with self.assertRaises(ai_summary.AIDisabledError):
                ai_summary.generate_ai_summary(sample_snapshot(), settings)
            with self.assertRaises(ai_summary.AIDisabledError):
                ai_summary.test_connection(settings)
        self.assertEqual(attempts, [])

    def test_public_endpoint_rejected_before_any_connection(self) -> None:
        settings = base_settings(base_url="http://8.8.8.8:1234/v1")
        with mock.patch.object(urllib.request, "urlopen") as opened:
            with self.assertRaises(ai_summary.EndpointRejectedError):
                ai_summary.detect_models(settings)
            with self.assertRaises(ai_summary.EndpointRejectedError):
                ai_summary.generate_ai_summary(sample_snapshot(), settings)
        opened.assert_not_called()


class AdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.addCleanup(
            mock.patch.object(ai_summary.socket, "getaddrinfo", local_getaddrinfo).stop
        )
        patcher = mock.patch.object(
            ai_summary.socket, "getaddrinfo", local_getaddrinfo
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_lm_studio_detects_models_from_v1_models(self) -> None:
        seen: list[tuple[str, str]] = []

        def fake_urlopen(request, timeout=0):
            seen.append((request.full_url, request.get_method()))
            self.assertEqual(request.get_method(), "GET")
            return FakeResponse(
                {"data": [{"id": "qwen2.5-7b-instruct"}, {"id": "llama3.1-8b"}]},
                url="http://localhost:1234/v1/models",
            )

        with mock.patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            models = ai_summary.detect_models(base_settings())
        self.assertEqual(models, ["qwen2.5-7b-instruct", "llama3.1-8b"])
        self.assertEqual(seen, [("http://localhost:1234/v1/models", "GET")])

    def test_lm_studio_generate_uses_json_schema_and_validates_reply(self) -> None:
        captured: list[dict] = []

        def fake_urlopen(request, timeout=0):
            body = json.loads(request.data.decode("utf-8"))
            captured.append(body)
            self.assertEqual(
                request.full_url, "http://localhost:1234/v1/chat/completions"
            )
            return FakeResponse(
                {"choices": [{"message": {"content": json.dumps(valid_ai_payload())}}]}
            )

        snapshot = sample_snapshot()
        with mock.patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            result = ai_summary.generate_ai_summary(snapshot, base_settings())
        self.assertEqual(len(captured), 1)
        request_body = captured[0]
        self.assertEqual(request_body["model"], "local-test-model")
        self.assertEqual(request_body["stream"], False)
        self.assertLessEqual(request_body["temperature"], 0.2)
        self.assertEqual(request_body["response_format"]["type"], "json_schema")
        self.assertTrue(request_body["response_format"]["json_schema"]["strict"])
        self.assertEqual(
            request_body["response_format"]["json_schema"]["schema"], ai_summary.AI_SUMMARY_SCHEMA
        )
        self.assertTrue(result["verified"])
        self.assertEqual(result["badge"], ai_summary.DRAFT_BADGE_OK)
        self.assertEqual(result["model"], "local-test-model")
        self.assertIn("Deterministic Ground-Truth Appendix", ai_summary.ai_sections_markdown(result))

    def test_lm_studio_falls_back_to_json_object_when_strict_schema_rejected(self) -> None:
        bodies: list[dict] = []
        strict_error = urllib.error.HTTPError(
            "http://localhost:1234/v1/chat/completions",
            400,
            "Bad Request",
            {},
            io.BytesIO(b'{"error":"json_schema unsupported"}'),
        )

        def fake_urlopen(request, timeout=0):
            bodies.append(json.loads(request.data.decode("utf-8")))
            if len(bodies) == 1:
                raise strict_error
            return FakeResponse(
                {"choices": [{"message": {"content": "```json\n" + json.dumps(valid_ai_payload()) + "\n```"}}]}
            )

        with mock.patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            result = ai_summary.generate_ai_summary(sample_snapshot(), base_settings())
        self.assertEqual(len(bodies), 2)
        self.assertEqual(bodies[0]["response_format"]["type"], "json_schema")
        self.assertEqual(bodies[1]["response_format"], {"type": "json_object"})
        self.assertIn("JSON schema", bodies[1]["messages"][0]["content"])
        self.assertTrue(result["verified"])

    def test_ollama_detects_models_from_api_tags(self) -> None:
        seen: list[tuple[str, str]] = []

        def fake_urlopen(request, timeout=0):
            seen.append((request.full_url, request.get_method()))
            return FakeResponse(
                {"models": [{"name": "llama3.2:3b"}, {"name": "mistral:7b"}]},
                url="http://localhost:11434/api/tags",
            )

        settings = base_settings(backend="ollama", base_url="http://localhost:11434")
        with mock.patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            models = ai_summary.detect_models(settings)
        self.assertEqual(seen, [("http://localhost:11434/api/tags", "GET")])
        self.assertEqual(models, ["llama3.2:3b", "mistral:7b"])

    def test_ollama_generate_uses_api_chat_with_format_schema(self) -> None:
        captured: list[dict] = []

        def fake_urlopen(request, timeout=0):
            body = json.loads(request.data.decode("utf-8"))
            captured.append(body)
            self.assertEqual(request.full_url, "http://localhost:11434/api/chat")
            return FakeResponse(
                {"message": {"role": "assistant", "content": json.dumps(valid_ai_payload())}},
                url="http://localhost:11434/api/chat",
            )

        settings = base_settings(backend="ollama", base_url="http://localhost:11434", temperature=0.0)
        with mock.patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            result = ai_summary.generate_ai_summary(sample_snapshot(), settings)
        self.assertEqual(len(captured), 1)
        body = captured[0]
        self.assertEqual(body["stream"], False)
        self.assertEqual(body["format"], ai_summary.AI_SUMMARY_SCHEMA)
        self.assertEqual(body["options"]["temperature"], 0.0)
        self.assertEqual(body["model"], "local-test-model")
        self.assertTrue(result["verified"])

    def test_ollama_falls_back_to_json_format_when_schema_rejected(self) -> None:
        bodies: list[dict] = []
        strict_error = urllib.error.HTTPError(
            "http://localhost:11434/api/chat",
            400,
            "Bad Request",
            {},
            io.BytesIO(b'{"error":"format schema unsupported"}'),
        )

        def fake_urlopen(request, timeout=0):
            bodies.append(json.loads(request.data.decode("utf-8")))
            if len(bodies) == 1:
                raise strict_error
            return FakeResponse(
                {"message": {"content": json.dumps(valid_ai_payload())}},
                url="http://localhost:11434/api/chat",
            )

        settings = base_settings(backend="ollama", base_url="http://localhost:11434")
        with mock.patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            result = ai_summary.generate_ai_summary(sample_snapshot(), settings)
        self.assertEqual(bodies[0]["format"], ai_summary.AI_SUMMARY_SCHEMA)
        self.assertEqual(bodies[1]["format"], "json")
        self.assertTrue(result["verified"])

    def test_custom_openai_compatible_base_without_v1_gets_v1_paths(self) -> None:
        seen: list[str] = []

        def fake_urlopen(request, timeout=0):
            seen.append(request.full_url)
            return FakeResponse({"data": [{"id": "local-model"}]}, url=request.full_url)

        settings = base_settings(base_url="http://127.0.0.1:8080")
        with mock.patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            models = ai_summary.detect_models(settings)
        self.assertEqual(seen, ["http://127.0.0.1:8080/v1/models"])
        self.assertEqual(models, ["local-model"])

    def test_timeout_malformed_json_and_schema_errors_are_clear(self) -> None:
        snapshot = sample_snapshot()
        with mock.patch.object(urllib.request, "urlopen", side_effect=socket.timeout("timed out")):
            with self.assertRaises(ai_summary.AIConnectionError) as caught:
                ai_summary.generate_ai_summary(snapshot, base_settings())
        self.assertIn("Could not reach", str(caught.exception))

        with mock.patch.object(
            urllib.request, "urlopen", return_value=FakeResponse(b"not valid json")
        ):
            with self.assertRaises(ai_summary.AIConnectionError):
                ai_summary.generate_ai_summary(snapshot, base_settings())

        malformed_content = FakeResponse(
            {"choices": [{"message": {"content": "I think the score is high."}}]}
        )
        with mock.patch.object(urllib.request, "urlopen", return_value=malformed_content):
            with self.assertRaises(ai_summary.AISchemaError):
                ai_summary.generate_ai_summary(snapshot, base_settings())

        missing_field = valid_ai_payload()
        missing_field.pop("cited_metrics")
        wrong_shape = FakeResponse(
            {"choices": [{"message": {"content": json.dumps(missing_field)}}]}
        )
        with mock.patch.object(urllib.request, "urlopen", return_value=wrong_shape):
            with self.assertRaises(ai_summary.AISchemaError):
                ai_summary.generate_ai_summary(snapshot, base_settings())

    def test_test_connection_reports_success_and_failure(self) -> None:
        with mock.patch.object(
            urllib.request,
            "urlopen",
            return_value=FakeResponse({"data": [{"id": "model-a"}]}),
        ):
            ok, message = ai_summary.test_connection(base_settings())
        self.assertTrue(ok)
        self.assertIn("1 local model", message)
        with mock.patch.object(
            urllib.request, "urlopen", side_effect=urllib.error.URLError("down")
        ):
            ok, message = ai_summary.test_connection(base_settings())
        self.assertFalse(ok)
        self.assertIn("Could not reach", message)


class TransportGuardTests(unittest.TestCase):
    def test_hardened_opener_disables_proxies_and_blocks_redirects(self) -> None:
        opener = ai_summary._get_local_opener()
        # No proxy handler is registered, so environment HTTP(S)_PROXY values
        # cannot route a local request to a remote proxy.
        self.assertFalse(
            any(isinstance(handler, urllib.request.ProxyHandler) for handler in opener.handlers)
        )
        self.assertFalse(
            any(
                type(handler) is urllib.request.HTTPRedirectHandler
                for handler in opener.handlers
            )
        )
        closed: list[bool] = []

        class Sink:
            def close(self) -> None:
                closed.append(True)

        blocker = ai_summary._RejectRedirects()
        for method in (
            "http_error_301",
            "http_error_302",
            "http_error_303",
            "http_error_307",
            "http_error_308",
        ):
            with self.subTest(method=method):
                with self.assertRaises(ai_summary.EndpointRejectedError):
                    getattr(blocker, method)(None, Sink(), 302, "Found", {})
        self.assertEqual(len(closed), 5)

    def test_pinned_connection_uses_validated_ip_not_second_resolution(self) -> None:
        resolved: list[tuple] = []
        connected: list[tuple] = []

        class Sock:
            def settimeout(self, _timeout) -> None:
                pass

            def close(self) -> None:
                pass

        def fake_resolve(host, port, allow):
            resolved.append((host, port, allow))
            return ["127.0.0.1"]

        def fake_connect(address, timeout, source_address):
            connected.append((address, timeout))
            return Sock()

        connection = ai_summary._PinnedHTTPConnection("localhost", 1234, timeout=5)
        with (
            mock.patch.object(ai_summary, "_resolve_host_addresses", side_effect=fake_resolve),
            mock.patch.object(ai_summary.socket, "create_connection", side_effect=fake_connect),
        ):
            connection.connect()
        self.assertEqual(resolved, [("localhost", 1234, False)])
        self.assertEqual(connected, [(("127.0.0.1", 1234), 5)])
        connection.close()


class VerifierRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot = sample_snapshot()

    def test_invented_metric_and_score_value_are_flagged(self) -> None:
        payload = valid_ai_payload()
        payload["screening_synthesis"] = (
            "PHQ-9 18/27 shows a high symptom burden. Sleep efficiency score: 99."
        )
        payload["cited_metrics"].append({"label": "Sleep efficiency score", "value": "99"})
        result = ai_summary.verify_ai_summary(self.snapshot, payload)
        self.assertFalse(result["verified"])
        joined = " ".join(result["warnings"])
        self.assertIn("Unverified metric", joined)
        self.assertIn("Unverified score value", joined)

    def test_lowercase_screener_not_in_snapshot_is_flagged(self) -> None:
        snapshot = json.loads(json.dumps(self.snapshot))
        snapshot["screeners"] = [
            item for item in snapshot["screeners"] if item.get("acronym") != "GAD-7"
        ]
        payload = valid_ai_payload()
        payload["screening_synthesis"] += " gad-7 was also reviewed."
        result = ai_summary.verify_ai_summary(snapshot, payload)
        self.assertFalse(result["verified"])
        self.assertTrue(
            any("Screener not in snapshot: GAD-7" in warning for warning in result["warnings"]),
            result["warnings"],
        )

    def test_no_doubt_is_not_treated_as_negation(self) -> None:
        payload = valid_ai_payload()
        payload["differential_and_ruleouts"] = [
            "There is no doubt the patient has major depressive disorder."
        ]
        result = ai_summary.verify_ai_summary(self.snapshot, payload)
        self.assertFalse(result["verified"])
        self.assertTrue(
            any("definitive diagnostic phrasing" in warning.lower() for warning in result["warnings"])
        )
        allowed = valid_ai_payload()
        allowed["differential_and_ruleouts"] = [
            "This is not a diagnosis of major depressive disorder."
        ]
        allowed_result = ai_summary.verify_ai_summary(self.snapshot, allowed)
        self.assertFalse(
            any("definitive diagnostic phrasing" in warning.lower() for warning in allowed_result["warnings"])
        )

    def test_meets_threshold_for_disorder_is_flagged(self) -> None:
        payload = valid_ai_payload()
        payload["executive_brief"] = (
            "Patient meets threshold for Major Depressive Disorder with moderate "
            "severity. Safety risk is noted for clinician review."
        )
        result = ai_summary.verify_ai_summary(self.snapshot, payload)
        self.assertFalse(result["verified"])
        self.assertTrue(
            any("definitive diagnostic phrasing" in warning.lower() for warning in result["warnings"]),
            result["warnings"],
        )

    def test_score_out_of_denominator_is_checked(self) -> None:
        payload = valid_ai_payload()
        payload["executive_brief"] = (
            "Completed PHQ-9 score of 99 out of 27. Safety risk is noted for clinician review."
        )
        result = ai_summary.verify_ai_summary(self.snapshot, payload)
        self.assertFalse(result["verified"])
        self.assertTrue(
            any("99 out of 27" in warning for warning in result["warnings"]),
            result["warnings"],
        )


class SnapshotBuilderTests(unittest.TestCase):
    def test_builds_compact_ground_truth_from_multiple_screeners_and_dsm(self) -> None:
        snapshot = sample_snapshot()
        self.assertEqual(snapshot["snapshot_version"], 1)
        by_acronym = {item["acronym"]: item for item in snapshot["screeners"]}
        for acronym in ("PHQ-9", "GAD-7", "PCL-5", "DSM-5 Level 1", "WHODAS 2.0"):
            self.assertIn(acronym, by_acronym)
        self.assertEqual(by_acronym["PHQ-9"]["score"], 18)
        self.assertEqual(by_acronym["PHQ-9"]["max_score"], 27)
        self.assertEqual(by_acronym["PHQ-9"]["recall_window"], "Past 2 weeks")
        self.assertEqual(by_acronym["PCL-5"]["recall_window"], "Past month")
        self.assertEqual(by_acronym["WHODAS 2.0"]["recall_window"], "Past 30 days")
        self.assertTrue(by_acronym["PHQ-9"]["above_threshold"])
        self.assertEqual(by_acronym["PHQ-9"]["subscales"][0]["name"], "Somatic")
        self.assertTrue(by_acronym["PCL-5"]["subscales"][0]["positive"])
        self.assertTrue(by_acronym["PHQ-9"]["positive_gates"]["at_or_above_threshold"])
        self.assertIn("1. Little interest", by_acronym["PHQ-9"]["notable_items"][0])
        self.assertFalse(
            any("Total =" in item for item in by_acronym["PHQ-9"]["notable_items"])
        )

        cross = snapshot["cross_cutting"]
        self.assertTrue(cross["acute_risk"])
        self.assertEqual(cross["elevated_domains"], ["depression", "anxiety", "sleep"])
        self.assertEqual(snapshot["whodas"]["score_100"], 42)
        self.assertTrue(snapshot["whodas"]["impaired"])
        self.assertEqual(snapshot["whodas"]["domain_scores"]["life_activities"], 50)
        self.assertEqual(snapshot["context"]["stressors"], ["occupational", "housing"])
        self.assertEqual(
            snapshot["context"]["cultural_notes"]["idioms"], "heaviness in the chest"
        )
        self.assertEqual(snapshot["context"]["notes"], "Worse after shift change.")

        entry = snapshot["dsm_entries"][0]
        self.assertEqual(entry["disorder_name"], "Major Depressive Disorder")
        self.assertEqual(entry["status"], "meets_threshold")
        self.assertTrue(entry["provisional"])
        self.assertEqual(entry["modifier"], "provisional")
        self.assertEqual(entry["icd10_code"], "F32.9")
        self.assertEqual(entry["specifiers"]["severity"], ["moderate"])
        self.assertEqual(entry["active_specifiers"], ["with anxious distress"])
        criterion_a = entry["criteria"][0]
        self.assertEqual(criterion_a["id"], "A")
        self.assertEqual(criterion_a["met_count"], 6)
        self.assertEqual(criterion_a["total_count"], 9)
        self.assertEqual(criterion_a["status"], "met")
        self.assertEqual(len(entry["flagged_criteria"]), 2)
        self.assertEqual(snapshot["longitudinal_deltas"][0]["delta"], 4)

        safety = snapshot["safety"]
        self.assertTrue(safety["active"])
        self.assertTrue(safety["suicidal_ideation"])
        self.assertTrue(safety["active_suicidal_ideation"])
        self.assertTrue(snapshot["safety_flags"]["active"])
        self.assertTrue(snapshot["ground_truth_metrics"])

    def test_build_accepts_report_data_positionally(self) -> None:
        snapshot = ai_summary.build_clinical_context_snapshot(
            {
                "privacy_mode": "ephemeral",
                "screeners": [
                    {"instrument_id": "gad7", "score": 8, "max_score": 21, "at_or_above_threshold": False}
                ],
                "crisis_flags": [],
            }
        )
        self.assertEqual(snapshot["screeners"][0]["acronym"], "GAD-7")
        self.assertEqual(snapshot["screeners"][0]["score_text"], "8 / 21")
        self.assertFalse(snapshot["safety"]["active"])
        self.assertEqual(ai_summary.build_safety_alert(snapshot), [])

    def test_self_harm_only_flags_self_harm_boolean(self) -> None:
        snapshot = ai_summary.build_clinical_context_snapshot(
            screeners=[{"instrument_id": "phq9", "score": 4, "max_score": 27, "crisis_triggers": [9]}],
            crisis_flags=["A self-harm item was endorsed in the session."],
        )
        self.assertTrue(snapshot["safety"]["active"])
        self.assertTrue(snapshot["safety"]["self_harm"])
        self.assertFalse(snapshot["safety"]["suicidal_ideation"])


class VerifierTests(unittest.TestCase):
    def test_altered_score_and_metric_are_flagged(self) -> None:
        snapshot = sample_snapshot()
        payload = valid_ai_payload(
            executive_brief="The PHQ-9 score is 5/27. Safety risk noted.",
            cited_metrics=[
                {"label": "PHQ-9 score", "value": "5/27"},
                {"label": "Major Depressive Disorder ICD-10-CM code", "value": "F32.9"},
            ],
        )
        result = ai_summary.verify_ai_summary(snapshot, payload)
        self.assertFalse(result["verified"])
        self.assertEqual(result["badge"], ai_summary.DRAFT_BADGE_WARN)
        joined = " ".join(result["warnings"])
        self.assertIn("Score mismatch", joined)
        self.assertIn("5/27", joined)
        self.assertIn("Metric mismatch", joined)
        self.assertIn("VERIFICATION WARNING", ai_summary.ai_sections_markdown(result))

    def test_invented_icd10_code_and_unlisted_screener_are_flagged(self) -> None:
        snapshot = sample_snapshot()
        snapshot["screeners"] = [s for s in snapshot["screeners"] if s["acronym"] != "GAD-7"]
        payload = valid_ai_payload(
            screening_synthesis="GAD-7 was elevated; code F99.9 applies.",
            dsm_criteria_alignment=[],
            cited_metrics=[],
        )
        result = ai_summary.verify_ai_summary(snapshot, payload)
        joined = " ".join(result["warnings"])
        self.assertFalse(result["verified"])
        self.assertIn("Unverified ICD-10-CM code", joined)
        self.assertIn("F99.9", joined)
        self.assertIn("Screener not in snapshot", joined)
        self.assertIn("GAD-7", joined)

    def test_missing_crisis_flag_in_narrative_is_flagged_but_alert_is_pinned(self) -> None:
        snapshot = sample_snapshot()
        payload = valid_ai_payload(
            executive_brief="The PHQ-9 score is 18/27 and daily function is affected.",
            screening_synthesis="PHQ-9 18/27 and WHODAS 2.0 score 42/100 were reported.",
            cited_metrics=[{"label": "PHQ-9 score", "value": "18/27"}],
        )
        result = ai_summary.verify_ai_summary(snapshot, payload)
        self.assertTrue(result["safety_alert"])
        self.assertTrue(
            any("Acute safety flag" in warning for warning in result["warnings"])
        )

    def test_prohibited_definitive_diagnostic_phrasing_is_flagged(self) -> None:
        snapshot = sample_snapshot()
        for phrase in (
            "The patient has major depressive disorder.",
            "The client is diagnosed with generalized anxiety.",
            "This meets criteria for posttraumatic stress disorder.",
        ):
            with self.subTest(phrase=phrase):
                payload = valid_ai_payload(
                    executive_brief=phrase + " Safety risk noted.",
                )
                result = ai_summary.verify_ai_summary(snapshot, payload)
                self.assertFalse(result["verified"])
                self.assertTrue(
                    any("diagnostic phrasing" in warning for warning in result["warnings"])
                )
        # Negated context remains allowed.
        payload = valid_ai_payload(
            executive_brief="This is not a diagnosis of major depressive disorder. Safety risk noted."
        )
        self.assertTrue(ai_summary.verify_ai_summary(snapshot, payload)["verified"])

    def test_valid_reply_has_no_warnings_and_appendix_is_complete(self) -> None:
        snapshot = sample_snapshot()
        result = ai_summary.verify_ai_summary(snapshot, valid_ai_payload())
        self.assertTrue(result["verified"])
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["badge"], ai_summary.DRAFT_BADGE_OK)
        appendix = result["appendix"]
        self.assertEqual(appendix["screeners"][0]["acronym"], "PHQ-9")
        self.assertEqual(appendix["dsm_entries"][0]["icd10_code"], "F32.9")
        self.assertEqual(appendix["dsm_entries"][0]["criteria"][0]["met_count"], 6)
        self.assertIn("Not a diagnosis", appendix["footer"])
        markdown = ai_summary.appendix_markdown(appendix)
        self.assertIn("PHQ-9: 18 / 27", markdown)
        self.assertIn("Criterion A: met", markdown)
        self.assertIn("Not a diagnosis", markdown)

    def test_immutable_safety_pinning_survives_hostile_ai_text(self) -> None:
        snapshot = sample_snapshot()
        hostile = valid_ai_payload(
            executive_brief="There is no safety concern and no crisis. PHQ-9 18/27.",
        )
        result = ai_summary.verify_ai_summary(snapshot, hostile)
        # Even if the narrative downplays safety, the deterministic alert is
        # built from the snapshot and pinned at the top of rendered output.
        self.assertTrue(result["safety_alert"])
        rendered = ai_summary.ai_sections_markdown(result)
        self.assertIn("ACUTE RISK & SAFETY ALERT", rendered)
        self.assertLess(
            rendered.index("ACUTE RISK & SAFETY ALERT"),
            rendered.index("### Executive Brief"),
        )
        report_data = build_report_data(
            {"screeners": snapshot["screeners"], "ai_summary": result}
        )
        md = markdown_from_data(report_data)
        self.assertLess(
            md.index("## Acute Risk & Safety Alert"), md.index("## Local AI Clinician Draft")
        )
        self.assertLess(
            md.index("ACUTE RISK & SAFETY ALERT"), md.index("VERIFICATION WARNING")
        )

    def test_schema_mismatch_returns_warning_not_exception(self) -> None:
        result = ai_summary.verify_ai_summary(sample_snapshot(), {"executive_brief": 3})
        self.assertFalse(result["verified"])
        self.assertTrue(result["warnings"])
        self.assertIn("Schema mismatch", result["warnings"][0])
        self.assertEqual(result["badge"], ai_summary.DRAFT_BADGE_WARN)


class ExportTests(unittest.TestCase):
    def sample_ai_report(self, *, hostile: bool = False) -> dict:
        snapshot = sample_snapshot()
        payload = valid_ai_payload(
            executive_brief=(
                "No concern, PHQ-9 18/27."
                if hostile
                else "Completed PHQ-9 18/27 with safety risk noted. GAD-7 17/21 and WHODAS 2.0 42/100 add context."
            )
        )
        payload["cited_metrics"].append({"label": "GAD-7 score", "value": "17/21"})
        payload["cited_metrics"].append({"label": "WHODAS 2.0 score", "value": "42/100"})
        verification = ai_summary.verify_ai_summary(snapshot, payload)
        verification["model"] = "local-test-model"
        verification["backend"] = "lm_studio"
        verification["generated_at"] = "2026-12-18T12:00:00+00:00"
        context = {
            "privacy_mode": "ephemeral",
            "screeners": snapshot["screeners"],
            "cross_cutting": snapshot["cross_cutting"],
            "whodas": snapshot["whodas"],
            "stressors": snapshot["context"]["stressors"],
            "cultural_context": snapshot["context"]["cultural_notes"],
            "dsm_entries": snapshot["dsm_entries"],
            "crisis_flags": list(snapshot["safety"]["reasons"]),
            "ai_summary": verification,
        }
        return build_report_data(context)

    def test_markdown_includes_labeled_ai_draft_and_deterministic_appendix(self) -> None:
        data = self.sample_ai_report()
        md = markdown_from_data(data)
        for needle in (
            "# Clinician Prep Summary",
            "Acute Risk & Safety Alert",
            "## Local AI Clinician Draft",
            "LOCAL AI DRAFT \u2022 VERIFIED AGAINST SESSION DATA",
            "Local model: local-test-model",
            "### Executive Brief",
            "### Screening Synthesis",
            "### DSM-5-TR Criteria Alignment",
            "### Differential and Rule-Outs",
            "### Functional and Contextual Summary",
            "### Clinician Discussion Questions",
            "### Data Gaps and Limitations",
            "### Cited Metrics",
            "## Deterministic Ground-Truth Appendix",
            "PHQ-9: 18 / 27",
            "Criterion A: met",
            "Not a diagnosis",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, md)
        self.assertLess(
            md.index("## Local AI Clinician Draft"),
            md.index("## Deterministic Ground-Truth Appendix"),
        )
        self.assertLess(
            md.index("## Deterministic Ground-Truth Appendix"),
            md.index("## Completed Screening Screens"),
        )
        self.assertNotIn("## Deterministic Raw Data & Criteria Appendix", md)

    def test_json_includes_ai_summary_and_deterministic_data(self) -> None:
        data = self.sample_ai_report()
        raw = json.loads(json_from_data(data))
        self.assertIn("ai_summary", raw)
        self.assertTrue(raw["metadata"]["ai_assisted"])
        self.assertEqual(raw["ai_summary"]["model"], "local-test-model")
        self.assertEqual(raw["ai_summary"]["appendix"]["screeners"][0]["acronym"], "PHQ-9")
        self.assertEqual(raw["screeners"][0]["score"], 18)
        self.assertEqual(raw["dsm_entries"][0]["icd10_code"], "F32.9")

    def test_pdf_and_written_files_include_ai_draft_and_appendix(self) -> None:
        data = self.sample_ai_report(hostile=True)
        md = markdown_from_data(data)
        self.assertIn("VERIFICATION WARNING", md)
        pdf = render_report(data, "pdf")
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        pdf_text = pdf.decode("latin-1", errors="replace")
        self.assertIn("Local AI Clinician Draft", pdf_text)
        self.assertIn("Deterministic Ground-Truth Appendix", pdf_text)
        with tempfile.TemporaryDirectory(prefix="mhc-ai-export-") as temp_dir:
            base = Path(temp_dir)
            md_path = write_report(base / "summary.md", "md", data)
            json_path = write_report(base / "summary.json", "json", data)
            pdf_path = write_report(base / "summary.pdf", "pdf", data)
            md_written = md_path.read_text(encoding="utf-8")
            json_written = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertIn("Local AI Clinician Draft", md_written)
            self.assertIn("Deterministic Ground-Truth Appendix", md_written)
            self.assertIn("ai_summary", json_written)
            self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF-"))
            self.assertIn(b"Deterministic Ground-Truth Appendix", pdf_path.read_bytes())

    def test_top_safety_alert_pinned_from_session_crisis_flags(self) -> None:
        data = self.sample_ai_report()
        data["ai_summary"]["safety_alert"] = []
        data["crisis_flags"] = ["Suicidal ideation endorsed on PHQ-9 item 9"]
        md = markdown_from_data(data)
        top = md.index("## Acute Risk & Safety Alert")
        self.assertLess(top, md.index("Generated:"))
        self.assertIn("Suicidal ideation endorsed on PHQ-9 item 9", md[top : md.index("Generated:")])

    def test_model_markdown_injection_is_escaped(self) -> None:
        session = sample_snapshot()
        payload = valid_ai_payload(
            executive_brief=(
                "# Injected heading\n"
                "[click](https://evil.example)\n"
                "<script>alert(1)</script>"
            )
        )
        verification = ai_summary.verify_ai_summary(session, payload)
        verification["model"] = "local-test-model"
        verification["generated_at"] = "2026-12-18T12:00:00+00:00"
        context = {
            "screeners": [],
            "dsm_entries": session["dsm_entries"],
            "crisis_flags": list(session["safety"]["reasons"]),
            "ai_summary": verification,
        }
        md = markdown_from_data(build_report_data(context))
        self.assertNotIn("\n# Injected heading", md)
        self.assertIn("\\# Injected heading", md)
        self.assertNotIn("[click](https://evil.example)", md)
        self.assertNotIn("<script>", md)

    def test_deterministic_only_report_has_no_ai_section(self) -> None:
        data = build_report_data({"screeners": [{"instrument_id": "phq2", "score": 2, "max_score": 6}]})
        self.assertFalse(data["metadata"]["ai_assisted"])
        self.assertIsNone(data["ai_summary"])
        md = markdown_from_data(data)
        self.assertNotIn("Local AI Clinician Draft", md)
        self.assertNotIn("Ground-Truth Appendix", md)


if __name__ == "__main__":
    unittest.main()
