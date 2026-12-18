"""Opt-in, local-only clinician summary generation and verification.

This module is pure standard library. It never runs when Local AI is disabled.
All endpoints are checked before each connection: only loopback is allowed by
default; private LAN and Tailscale CGNAT ranges require an explicit opt-in.
Public addresses and external domains are rejected after hostname resolution.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import math
import re
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from .instruments import list_instruments

BACKENDS = ("lm_studio", "ollama", "custom")
BACKEND_LABELS = {
    "lm_studio": "LM Studio",
    "ollama": "Ollama",
    "custom": "Custom OpenAI-Compatible",
}
DEFAULT_BASE_URLS = {
    "lm_studio": "http://localhost:1234/v1",
    "ollama": "http://localhost:11434",
    "custom": "http://localhost:8080/v1",
}
TEMPERATURES = (0.0, 0.1, 0.2)
MIN_TIMEOUT = 30
MAX_TIMEOUT = 180
TAILSCALE_NETWORK = ipaddress.ip_network("100.64.0.0/10")
PRIVATE_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    TAILSCALE_NETWORK,
)

DRAFT_BADGE_OK = "LOCAL AI DRAFT \u2022 VERIFIED AGAINST SESSION DATA"
DRAFT_BADGE_WARN = "VERIFICATION WARNING \u2014 REVIEW MISMATCHES"
NON_DIAGNOSTIC_FOOTER = (
    "Clinical preparation summary only. Not a diagnosis. It does not replace "
    "assessment by a licensed clinician. Every statement must be verified "
    "against the deterministic appendix and the session data."
)


class AISummaryError(ValueError):
    """Base error for local AI summary operations."""


class AIDisabledError(AISummaryError):
    """Raised when a local AI action is attempted while Local AI is off."""


class EndpointRejectedError(AISummaryError):
    """Raised when an endpoint is not loopback or an allowed private address."""


class AIConnectionError(AISummaryError):
    """Raised for local server timeouts, connection failures, or bad replies."""


class AISchemaError(AISummaryError):
    """Raised when a model reply does not match the required JSON structure."""


class AICancelledError(AISummaryError):
    """Raised when the user cancels an in-progress generation."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------- settings
def default_ai_settings() -> dict[str, Any]:
    return {
        "enabled": False,
        "backend": "lm_studio",
        "base_url": DEFAULT_BASE_URLS["lm_studio"],
        "allow_private_lan": False,
        "model": "",
        "models": [],
        "temperature": 0.1,
        "timeout": 60,
        "include_trends": False,
    }


def normalize_settings(settings: Mapping[str, Any] | None) -> dict[str, Any]:
    """Validate and normalize Local AI settings without any network access."""

    result = default_ai_settings()
    if not isinstance(settings, Mapping):
        return result
    result["enabled"] = bool(settings.get("enabled", False))
    backend = str(settings.get("backend") or "lm_studio")
    if backend not in BACKENDS:
        backend = "lm_studio"
    result["backend"] = backend
    raw_url = settings.get("base_url")
    if isinstance(raw_url, str) and raw_url.strip():
        result["base_url"] = raw_url.strip()
    else:
        result["base_url"] = DEFAULT_BASE_URLS[backend]
    result["allow_private_lan"] = bool(settings.get("allow_private_lan", False))
    model = settings.get("model")
    result["model"] = model.strip() if isinstance(model, str) else ""
    raw_models = settings.get("models")
    if isinstance(raw_models, (list, tuple)):
        clean: list[str] = []
        for item in raw_models:
            text = str(item).strip()
            if text and text not in clean:
                clean.append(text)
        result["models"] = clean
    try:
        temperature = float(settings.get("temperature", 0.1))
    except (TypeError, ValueError):
        temperature = 0.1
    if not math.isfinite(temperature):
        temperature = 0.1
    result["temperature"] = min(0.2, max(0.0, round(temperature, 1)))
    try:
        timeout = int(settings.get("timeout", 60))
    except (TypeError, ValueError):
        timeout = 60
    result["timeout"] = min(MAX_TIMEOUT, max(MIN_TIMEOUT, timeout))
    result["include_trends"] = bool(settings.get("include_trends", False))
    return result


# ---------------------------------------------------------- endpoint guard
def _is_private_lan(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(address, ipaddress.IPv6Address):
        mapped = address.ipv4_mapped
        if mapped is None:
            return False
        address = mapped
    return any(address in network for network in PRIVATE_NETWORKS)


def _address_allowed(
    address: ipaddress.IPv4Address | ipaddress.IPv6Address,
    *,
    allow_private_lan: bool,
) -> bool:
    if address.is_loopback:
        return True
    return bool(allow_private_lan and _is_private_lan(address))


def _parse_endpoint_parts(base_url: str) -> tuple[str, str, int]:
    if not isinstance(base_url, str) or not base_url.strip():
        raise EndpointRejectedError("Enter a local server URL.")
    text = base_url.strip()
    if any(character in text for character in ("\r", "\n", "\x00")):
        raise EndpointRejectedError("The server URL contains invalid characters.")
    parsed = urllib.parse.urlsplit(text)
    if parsed.scheme.lower() not in ("http", "https"):
        raise EndpointRejectedError("Only local http or https URLs are allowed.")
    if parsed.username or parsed.password:
        raise EndpointRejectedError("Do not put credentials in the server URL.")
    host = (parsed.hostname or "").strip().rstrip(".").lower()
    if not host:
        raise EndpointRejectedError("Enter a local server URL with a host name.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise EndpointRejectedError("The server URL has an invalid port.") from exc
    return text, host, int(port or (443 if parsed.scheme.lower() == "https" else 80))


def _resolve_host_addresses(host: str, port: int, allow_private_lan: bool) -> list[str]:
    clean_host = host.strip().rstrip(".").split(chr(37), 1)[0].lower()
    try:
        literal = ipaddress.ip_address(clean_host)
    except ValueError:
        literal = None
    if literal is not None:
        if not _address_allowed(literal, allow_private_lan=allow_private_lan):
            raise EndpointRejectedError(
                "This server address is public or outside the local allowlist."
            )
        return [str(literal)]
    try:
        answers = socket.getaddrinfo(clean_host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError) as exc:
        raise EndpointRejectedError("The local server host name could not be resolved.") from exc
    if not answers:
        raise EndpointRejectedError("The local server host name did not resolve.")
    resolved: list[str] = []
    for _family, _socktype, _proto, _canonname, sockaddr in answers:
        raw = str(sockaddr[0]).split(chr(37), 1)[0]
        try:
            address = ipaddress.ip_address(raw)
        except ValueError as exc:
            raise EndpointRejectedError("The server host resolved to an invalid address.") from exc
        if not _address_allowed(address, allow_private_lan=allow_private_lan):
            raise EndpointRejectedError(
                "The server host resolves to a public address and was rejected."
            )
        resolved.append(str(address))
    if not resolved:
        raise EndpointRejectedError("The local server host name did not resolve.")
    return resolved


def validate_endpoint(base_url: str, *, allow_private_lan: bool = False) -> str:
    """Validate a base URL and resolve the hostname before any connection.

    Loopback is always allowed. RFC1918 and Tailscale CGNAT ranges are allowed
    only when ``allow_private_lan`` is true. Any public or non-allowed address
    in the DNS answer rejects the whole endpoint.
    """

    text, host, port = _parse_endpoint_parts(base_url)
    _resolve_host_addresses(host, port, allow_private_lan)
    return text


def endpoint_indicator(
    base_url: str,
    *,
    allow_private_lan: bool = False,
    resolve_hostname: bool = True,
) -> tuple[bool, str]:
    """Return a live validation status for the settings view.

    The UI calls this with ``resolve_hostname=False`` to avoid blocking Tk on
    DNS work; the full resolution guard still runs before every connection.
    """

    try:
        _text, host, port = _parse_endpoint_parts(base_url)
        literal = None
        try:
            literal = ipaddress.ip_address(host.split(chr(37), 1)[0])
        except ValueError:
            literal = None
        if literal is not None:
            _resolve_host_addresses(host, port, allow_private_lan)
        elif resolve_hostname or host in ("localhost", "localhost.localdomain"):
            _resolve_host_addresses(host, port, allow_private_lan)
        else:
            return True, "Host name will be verified before connecting."
    except AISummaryError as exc:
        return False, str(exc)
    return True, "Local endpoint allowed."


# ------------------------------------------------------------- HTTP helper
_REAL_URLOPEN = urllib.request.urlopen
_ACTIVE_LOCK = threading.Lock()
_ACTIVE_CONNECTIONS: dict[int, set[Any]] = {}
_REQUEST_LOCAL = threading.local()
_LOCAL_OPENER: urllib.request.OpenerDirector | None = None


def _join_url(base_url: str, suffix: str) -> str:
    return base_url.rstrip("/") + suffix


def _openai_root(base_url: str) -> str:
    text = base_url.rstrip("/")
    parsed = urllib.parse.urlsplit(text)
    if not parsed.path or parsed.path == "/":
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}/v1"
    return text


def _connect_address(host: str, port: int) -> str:
    allow = bool(getattr(_REQUEST_LOCAL, "allow_private_lan", False))
    return _resolve_host_addresses(host, port, allow)[0]


class _PinnedConnectionMixin:
    def _open_pinned_socket(self, *, tls: bool = False) -> None:
        address = _connect_address(self.host, self.port)
        sock = socket.create_connection((address, self.port), self.timeout, self.source_address)
        sock.settimeout(self.timeout)
        try:
            if tls:
                sock = self._context.wrap_socket(
                    sock, server_hostname=self._tunnel_host or self.host
                )
            self.sock = sock
            key = int(getattr(_REQUEST_LOCAL, "cancel_key", 0))
            with _ACTIVE_LOCK:
                _ACTIVE_CONNECTIONS.setdefault(key, set()).add(self)
        except Exception:
            sock.close()
            raise

    def close(self) -> None:
        try:
            super().close()
        finally:
            key = int(getattr(_REQUEST_LOCAL, "cancel_key", 0))
            with _ACTIVE_LOCK:
                connections = _ACTIVE_CONNECTIONS.get(key)
                if connections is not None:
                    connections.discard(self)
                    if not connections:
                        _ACTIVE_CONNECTIONS.pop(key, None)


class _PinnedHTTPConnection(_PinnedConnectionMixin, http.client.HTTPConnection):
    def connect(self) -> None:
        self._open_pinned_socket()


class _PinnedHTTPSConnection(_PinnedConnectionMixin, http.client.HTTPSConnection):
    def connect(self) -> None:
        self._open_pinned_socket(tls=True)


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req: urllib.request.Request) -> Any:
        return self.do_open(_PinnedHTTPConnection, req)


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req: urllib.request.Request) -> Any:
        return self.do_open(_PinnedHTTPSConnection, req, context=self._context)


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def _block(self, req: Any, fp: Any, code: int, msg: str, headers: Any) -> Any:
        close = getattr(fp, "close", None)
        if callable(close):
            try:
                close()
            except Exception:  # noqa: BLE001 - best-effort close only
                pass
        raise EndpointRejectedError(
            "The local server tried to redirect; redirects are blocked."
        )

    http_error_301 = _block
    http_error_302 = _block
    http_error_303 = _block
    http_error_307 = _block
    http_error_308 = _block


def _get_local_opener() -> urllib.request.OpenerDirector:
    global _LOCAL_OPENER
    if _LOCAL_OPENER is None:
        opener = urllib.request.OpenerDirector()
        for handler in (
            urllib.request.ProxyHandler({}),
            _PinnedHTTPHandler(),
            _PinnedHTTPSHandler(),
            _RejectRedirects(),
            urllib.request.HTTPDefaultErrorHandler(),
            urllib.request.HTTPErrorProcessor(),
        ):
            opener.add_handler(handler)
        _LOCAL_OPENER = opener
    return _LOCAL_OPENER


def _close_active_connections(key: int) -> None:
    with _ACTIVE_LOCK:
        connections = list(_ACTIVE_CONNECTIONS.get(key, ()))
    for connection in connections:
        try:
            connection.close()
        except Exception:  # noqa: BLE001 - best-effort cancel close
            pass


def _perform_request(
    request: urllib.request.Request,
    *,
    timeout: int,
    allow_private_lan: bool,
    cancel_event: Any = None,
) -> Any:
    # Tests patch urllib.request.urlopen with offline responses. Production
    # uses the hardened opener below with proxies disabled, redirects blocked,
    # and connections pinned to the validated DNS address.
    if urllib.request.urlopen is not _REAL_URLOPEN:
        return urllib.request.urlopen(request, timeout=timeout)
    key = id(cancel_event) if cancel_event is not None else 0
    _REQUEST_LOCAL.allow_private_lan = allow_private_lan
    _REQUEST_LOCAL.cancel_key = key
    done = threading.Event()
    watcher = None
    if cancel_event is not None:
        def watch() -> None:
            while not done.is_set():
                if cancel_event.wait(0.05):
                    _close_active_connections(key)
                    return

        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
    try:
        return _get_local_opener().open(request, timeout=timeout)
    finally:
        done.set()
        if watcher is not None:
            watcher.join(timeout=0.1)
        _REQUEST_LOCAL.allow_private_lan = False
        _REQUEST_LOCAL.cancel_key = 0


def _http_json(
    method: str,
    url: str,
    *,
    payload: Mapping[str, Any] | None = None,
    timeout: int = 60,
    allow_private_lan: bool = False,
    cancel_event: Any = None,
) -> dict[str, Any]:
    if cancel_event is not None and cancel_event.is_set():
        raise AICancelledError("Generation cancelled.")
    validate_endpoint(url, allow_private_lan=allow_private_lan)
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _perform_request(
            request,
            timeout=timeout,
            allow_private_lan=allow_private_lan,
            cancel_event=cancel_event,
        ) as response:
            final_url = str(response.geturl() or url)
            try:
                validate_endpoint(final_url, allow_private_lan=allow_private_lan)
            except EndpointRejectedError as exc:
                raise EndpointRejectedError(
                    "The local server redirected to a non-local address and was stopped."
                ) from exc
            raw = response.read(4_000_000)
    except urllib.error.HTTPError as exc:
        status = exc.code
        close = getattr(exc, "close", None)
        if callable(close):
            try:
                close()
            except Exception:  # noqa: BLE001 - best-effort close only
                pass
        raise _HTTPStatusError(status) from exc
    except AISummaryError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        if cancel_event is not None and cancel_event.is_set():
            raise AICancelledError("Generation cancelled.") from exc
        raise AIConnectionError(
            "Could not reach the local model server. Check that it is running and try again."
        ) from exc
    try:
        text = raw.decode("utf-8")
        parsed = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AIConnectionError("The local model server returned malformed JSON.") from exc
    if not isinstance(parsed, dict):
        raise AIConnectionError("The local model server returned an unexpected reply.")
    return parsed


class _HTTPStatusError(AIConnectionError):
    def __init__(self, status: int) -> None:
        super().__init__(f"The local model server returned HTTP {status}.")
        self.status = status


def _loads_models(payload: Mapping[str, Any], backend: str) -> list[str]:
    models: list[str] = []
    if backend == "ollama":
        items = payload.get("models")
        if isinstance(items, list):
            for item in items:
                if isinstance(item, Mapping):
                    name = item.get("name") or item.get("model")
                    if isinstance(name, str) and name.strip():
                        models.append(name.strip())
    else:
        items = payload.get("data")
        if isinstance(items, list):
            for item in items:
                if isinstance(item, Mapping):
                    name = item.get("id") or item.get("name")
                    if isinstance(name, str) and name.strip():
                        models.append(name.strip())
    return list(dict.fromkeys(models))


def detect_models(
    settings: Mapping[str, Any],
    *,
    cancel_event: Any = None,
) -> list[str]:
    """List local models. Makes no network call while Local AI is off."""

    normalized = normalize_settings(settings)
    if not normalized["enabled"]:
        raise AIDisabledError("Local AI is off. Enable it in Privacy and Settings first.")
    backend = normalized["backend"]
    if backend == "ollama":
        url = _join_url(normalized["base_url"], "/api/tags")
    else:
        url = _join_url(_openai_root(normalized["base_url"]), "/models")
    payload = _http_json(
        "GET",
        url,
        timeout=normalized["timeout"],
        allow_private_lan=normalized["allow_private_lan"],
        cancel_event=cancel_event,
    )
    return _loads_models(payload, backend)


# ------------------------------------------------------------ JSON schema
AI_SUMMARY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "executive_brief",
        "screening_synthesis",
        "dsm_criteria_alignment",
        "differential_and_ruleouts",
        "functional_and_contextual_summary",
        "clinician_discussion_questions",
        "data_gaps_and_limitations",
        "cited_metrics",
    ],
    "properties": {
        "executive_brief": {"type": "string"},
        "screening_synthesis": {"type": "string"},
        "dsm_criteria_alignment": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "disorder",
                    "endorsed_criteria",
                    "unmet_or_pending",
                    "subtype",
                    "specifiers",
                    "icd10_code",
                ],
                "properties": {
                    "disorder": {"type": "string"},
                    "endorsed_criteria": {"type": "array", "items": {"type": "string"}},
                    "unmet_or_pending": {"type": "array", "items": {"type": "string"}},
                    "subtype": {"type": "string"},
                    "specifiers": {"type": "array", "items": {"type": "string"}},
                    "icd10_code": {"type": "string"},
                },
            },
        },
        "differential_and_ruleouts": {
            "type": "array",
            "items": {"type": "string"},
        },
        "functional_and_contextual_summary": {"type": "string"},
        "clinician_discussion_questions": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 5,
            "maxItems": 8,
        },
        "data_gaps_and_limitations": {
            "type": "array",
            "items": {"type": "string"},
        },
        "cited_metrics": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["label", "value"],
                "properties": {
                    "label": {"type": "string"},
                    "value": {"type": "string"},
                },
            },
        },
    },
}

SYSTEM_PROMPT = (
    "You are a local clinical documentation assistant preparing a handoff brief "
    "from a deterministic JSON snapshot. Ground every statement only in the "
    "provided JSON snapshot. Never invent scores, symptoms, timelines, "
    "conditions, or treatments. Do not state a final diagnosis; use neutral "
    "screening and reference-checkpoint language. Preserve all safety flags. "
    "Write concise, neutral text that a busy clinician can scan quickly. "
    "Return only one JSON object that matches the requested schema. Put every "
    "score, cutoff, or code you mention into cited_metrics."
)


def _schema_grounding_prompt() -> str:
    compact = json.dumps(AI_SUMMARY_SCHEMA, separators=(",", ":"), ensure_ascii=False)
    return (
        "Return a single JSON object and nothing else. It must match this JSON "
        f"schema exactly: {compact}"
    )


def _extract_content(payload: Mapping[str, Any], backend: str) -> str:
    if backend == "ollama":
        message = payload.get("message")
        if isinstance(message, Mapping) and isinstance(message.get("content"), str):
            return str(message["content"])
        if isinstance(payload.get("response"), str):
            return str(payload["response"])
        raise AIConnectionError("The local Ollama reply had no message content.")
    choices = payload.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, Mapping):
            message = first.get("message")
            if isinstance(message, Mapping):
                content = message.get("content")
                if isinstance(content, str):
                    return content
                if isinstance(content, list):
                    parts: list[str] = []
                    for part in content:
                        if isinstance(part, Mapping) and isinstance(part.get("text"), str):
                            parts.append(str(part["text"]))
                    if parts:
                        return "".join(parts)
        if isinstance(first, Mapping) and isinstance(first.get("text"), str):
            return str(first["text"])
    raise AIConnectionError("The local model reply had no message content.")


def _parse_json_content(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise AISchemaError("The local model did not return valid JSON.") from exc
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError as inner:
            raise AISchemaError("The local model did not return valid JSON.") from inner
    if not isinstance(parsed, dict):
        raise AISchemaError("The local model returned JSON that is not an object.")
    return parsed


def _json_safe_scalar(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return "".join(
            character
            for character in value.replace("\r\n", "\n").replace("\r", "\n")
            if character in ("\n", "\t") or ord(character) >= 32
        )[:20_000]
    return str(value)[:20_000]


def validate_ai_payload(parsed: Any) -> dict[str, Any]:
    """Validate the strict output schema and return a normalized copy."""

    if not isinstance(parsed, Mapping):
        raise AISchemaError("The local model did not return a JSON object.")
    required = (
        "executive_brief",
        "screening_synthesis",
        "dsm_criteria_alignment",
        "differential_and_ruleouts",
        "functional_and_contextual_summary",
        "clinician_discussion_questions",
        "data_gaps_and_limitations",
        "cited_metrics",
    )
    missing = [key for key in required if key not in parsed]
    if missing:
        raise AISchemaError(f"The local model reply is missing: {', '.join(missing)}.")
    clean: dict[str, Any] = {}
    for key in ("executive_brief", "screening_synthesis", "functional_and_contextual_summary"):
        value = parsed.get(key)
        if not isinstance(value, str):
            raise AISchemaError(f"The field {key} must be text.")
        clean[key] = _json_safe_scalar(value).strip()
    for key in ("differential_and_ruleouts", "data_gaps_and_limitations"):
        value = parsed.get(key)
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise AISchemaError(f"The field {key} must be a list of text items.")
        clean[key] = [_json_safe_scalar(item).strip() for item in value if item.strip()]
    questions = parsed.get("clinician_discussion_questions")
    if not isinstance(questions, list) or any(not isinstance(item, str) for item in questions):
        raise AISchemaError("clinician_discussion_questions must be a list of text items.")
    question_list = [_json_safe_scalar(item).strip() for item in questions if item.strip()]
    if not 5 <= len(question_list) <= 8:
        raise AISchemaError("clinician_discussion_questions must contain 5 to 8 questions.")
    clean["clinician_discussion_questions"] = question_list
    alignment = parsed.get("dsm_criteria_alignment")
    if not isinstance(alignment, list):
        raise AISchemaError("dsm_criteria_alignment must be a list.")
    clean_alignment: list[dict[str, Any]] = []
    for item in alignment:
        if isinstance(item, str):
            clean_alignment.append(
                {
                    "disorder": _json_safe_scalar(item).strip(),
                    "endorsed_criteria": [],
                    "unmet_or_pending": [],
                    "subtype": "",
                    "specifiers": [],
                    "icd10_code": "",
                }
            )
            continue
        if not isinstance(item, Mapping):
            raise AISchemaError("dsm_criteria_alignment entries must be objects or text.")
        clean_alignment.append(
            {
                "disorder": _json_safe_scalar(item.get("disorder", "")).strip(),
                "endorsed_criteria": [
                    _json_safe_scalar(entry).strip()
                    for entry in (item.get("endorsed_criteria") or [])
                    if isinstance(entry, str) and entry.strip()
                ]
                if isinstance(item.get("endorsed_criteria", []), list)
                else [],
                "unmet_or_pending": [
                    _json_safe_scalar(entry).strip()
                    for entry in (item.get("unmet_or_pending") or [])
                    if isinstance(entry, str) and entry.strip()
                ]
                if isinstance(item.get("unmet_or_pending", []), list)
                else [],
                "subtype": _json_safe_scalar(item.get("subtype", "")).strip(),
                "specifiers": [
                    _json_safe_scalar(entry).strip()
                    for entry in (item.get("specifiers") or [])
                    if isinstance(entry, str) and entry.strip()
                ]
                if isinstance(item.get("specifiers", []), list)
                else [],
                "icd10_code": _json_safe_scalar(item.get("icd10_code", "")).strip(),
            }
        )
    clean["dsm_criteria_alignment"] = clean_alignment
    metrics = parsed.get("cited_metrics")
    if not isinstance(metrics, list):
        raise AISchemaError("cited_metrics must be a list.")
    clean_metrics: list[dict[str, str]] = []
    for item in metrics:
        if not isinstance(item, Mapping):
            raise AISchemaError("cited_metrics entries must be objects.")
        label = item.get("label")
        value = item.get("value")
        if not isinstance(label, str) or not label.strip():
            raise AISchemaError("Each cited metric needs a text label.")
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise AISchemaError("Each cited metric needs a text or number value.")
        clean_metrics.append(
            {"label": _json_safe_scalar(label).strip(), "value": _json_safe_scalar(value).strip()}
        )
    clean["cited_metrics"] = clean_metrics
    return clean


# ---------------------------------------------------------- snapshot builder
def _mapping_or_empty(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _clean_text(value: Any, limit: int = 20_000) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch for ch in text if ch in ("\n", "\t") or ord(ch) >= 32)
    return text[:limit]


def _score_text(score: Any, max_score: Any) -> str:
    if score is None or max_score is None:
        return ""
    return f"{score} / {max_score}"


def _screener_catalog_entry(instrument_id: Any) -> Mapping[str, Any] | None:
    if not isinstance(instrument_id, str) or not instrument_id:
        return None
    try:
        for instrument in list_instruments():
            if instrument.id == instrument_id:
                return {
                    "acronym": instrument.short_name,
                    "name": instrument.title,
                    "screen_name": instrument.screen_name,
                    "recall_window": instrument.source.recall_period,
                    "item_count": instrument.item_count,
                }
    except Exception:  # noqa: BLE001 - catalog lookup is best-effort enrichment
        return None
    return None


def _safety_flags(
    screeners: Sequence[Mapping[str, Any]],
    cross: Mapping[str, Any] | None,
    crisis_flags: Sequence[Any],
    explicit: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    reasons: list[str] = []
    for item in crisis_flags:
        text = _clean_text(item).strip()
        if text and text not in reasons:
            reasons.append(text)
    if isinstance(explicit, Mapping):
        for key in ("reasons", "flags", "crisis_flags"):
            values = explicit.get(key)
            if isinstance(values, (list, tuple)):
                for item in values:
                    text = _clean_text(item).strip()
                    if text and text not in reasons:
                        reasons.append(text)
            elif isinstance(values, str) and values.strip() and values.strip() not in reasons:
                reasons.append(values.strip())
    for screener in screeners:
        triggers = screener.get("crisis_triggers") or []
        if triggers:
            acronym = screener.get("acronym") or screener.get("name") or "screener"
            text = f"{acronym} has endorsed safety item(s)."
            if text not in reasons:
                reasons.append(text)
    if cross and (cross.get("acute_risk") or cross.get("risk_domains")):
        text = "Cross-cutting suicidal ideation or acute safety items were endorsed."
        if text not in reasons:
            reasons.append(text)
    joined = " ".join(reasons).lower()
    active = bool(reasons)
    if isinstance(explicit, Mapping) and explicit.get("active") is True:
        active = True
        if not reasons:
            reasons.append("An acute safety flag is active in this session.")
    suicidal = any(
        token in joined
        for token in ("suicid", "thoughts of death", "ending my life", "end my life", "better off dead")
    )
    if cross and (cross.get("acute_risk") or cross.get("risk_domains")):
        suicidal = True
    self_harm = any(token in joined for token in ("self-harm", "self harm", "hurt myself", "harm myself", "harming myself"))
    if active and not suicidal and not self_harm:
        # Any acute trigger is treated as a safety alert even when the short
        # reason text does not use a specific keyword.
        self_harm = True
    return {
        "active": active,
        "crisis_active": active,
        "suicidal_ideation": suicidal,
        "active_suicidal_ideation": suicidal,
        "self_harm": self_harm,
        "active_self_harm": self_harm,
        "reasons": reasons,
        "flags": list(crisis_flags),
        "explicit": bool(reasons),
    }


def build_clinical_context_snapshot(
    report_data: Mapping[str, Any] | None = None,
    *,
    screeners: Sequence[Mapping[str, Any]] | None = None,
    cross_cutting: Mapping[str, Any] | None = None,
    whodas: Mapping[str, Any] | None = None,
    stressors: Sequence[Any] | None = None,
    cultural_context: Mapping[str, Any] | None = None,
    dsm_entries: Sequence[Mapping[str, Any]] | None = None,
    crisis_flags: Sequence[Any] | None = None,
    safety_flags: Mapping[str, Any] | None = None,
    trends: Sequence[Mapping[str, Any]] | None = None,
    notes: str | None = None,
    privacy_mode: str | None = None,
    include_longitudinal: bool = False,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Build a compact deterministic snapshot from verified session state."""

    source = _mapping_or_empty(report_data)
    raw_screeners = list(screeners) if screeners is not None else list(source.get("screeners") or [])
    raw_cross = cross_cutting if cross_cutting is not None else source.get("cross_cutting")
    raw_whodas = whodas if whodas is not None else source.get("whodas")
    raw_stressors = list(stressors) if stressors is not None else list(source.get("stressors") or [])
    raw_cultural = cultural_context if cultural_context is not None else source.get("cultural_context")
    raw_dsm = list(dsm_entries) if dsm_entries is not None else list(source.get("dsm_entries") or [])
    raw_crisis = list(crisis_flags) if crisis_flags is not None else list(source.get("crisis_flags") or [])
    raw_notes = notes if notes is not None else source.get("notes") or ""
    mode = privacy_mode if privacy_mode is not None else source.get("privacy_mode") or "ephemeral"

    clean_screeners: list[dict[str, Any]] = []
    for item in raw_screeners:
        if not isinstance(item, Mapping):
            continue
        instrument_id = item.get("instrument_id")
        catalog = _screener_catalog_entry(instrument_id)
        acronym = str(
            item.get("acronym")
            or (catalog or {}).get("acronym")
            or item.get("short_name")
            or item.get("screen_name")
            or instrument_id
            or ""
        ).strip()
        full_name = str(
            item.get("full_name")
            or (catalog or {}).get("name")
            or item.get("name")
            or item.get("screen_name")
            or acronym
        ).strip()
        recall = str(
            item.get("recall_window")
            or (catalog or {}).get("recall_window")
            or ""
        ).strip()
        score = item.get("score")
        max_score = item.get("max_score")
        subscales_in = item.get("subscales") or []
        domains_in = item.get("domains") or []
        subscales: list[dict[str, Any]] = []
        for group in (subscales_in, domains_in):
            if not isinstance(group, list):
                continue
            for sub in group:
                if not isinstance(sub, Mapping):
                    continue
                subscales.append(
                    {
                        "id": _clean_text(sub.get("id")),
                        "name": _clean_text(sub.get("name") or sub.get("id")),
                        "score": sub.get("score"),
                        "max_score": sub.get("max_score"),
                        "band": _clean_text(sub.get("band")),
                        "positive": bool(sub.get("positive", False)),
                    }
                )
        endorsements = [
            _clean_text(entry).strip()
            for entry in (item.get("item_endorsements") or [])
            if _clean_text(entry).strip()
        ]
        notable = [
            entry
            for entry in endorsements
            if not entry.lower().startswith(("total", "score"))
        ][:8]
        clean_screeners.append(
            {
                "instrument_id": _clean_text(instrument_id),
                "acronym": acronym,
                "name": full_name,
                "recall_window": recall,
                "score": score,
                "max_score": max_score,
                "score_text": _score_text(score, max_score),
                "threshold": item.get("threshold"),
                "above_threshold": bool(item.get("at_or_above_threshold", False)),
                "severity_band": _clean_text(
                    item.get("severity_label") or item.get("severity_band") or ""
                ),
                "subscales": subscales,
                "positive_gates": {
                    "at_or_above_threshold": bool(item.get("at_or_above_threshold", False)),
                    "positive_subscales": [
                        sub["name"] or sub["id"] for sub in subscales if sub["positive"]
                    ],
                    "flags": [
                        _clean_text(flag) for flag in (item.get("flags") or []) if _clean_text(flag)
                    ],
                },
                "notable_items": notable,
                "crisis_triggers": [
                    number for number in (item.get("crisis_triggers") or []) if isinstance(number, int)
                ],
            }
        )

    clean_cross: dict[str, Any] | None = None
    if isinstance(raw_cross, Mapping):
        domains: list[dict[str, Any]] = []
        for domain in raw_cross.get("domains") or []:
            if not isinstance(domain, Mapping):
                continue
            domains.append(
                {
                    "id": _clean_text(domain.get("id")),
                    "name": _clean_text(domain.get("name") or domain.get("id")),
                    "score": domain.get("score"),
                    "max_score": domain.get("max_score"),
                    "elevated": bool(domain.get("elevated", False)),
                    "risk": bool(domain.get("risk", False)),
                }
            )
        elevated = raw_cross.get("elevated_domains")
        if not isinstance(elevated, list):
            elevated = [d["id"] for d in domains if d["elevated"]]
        clean_cross = {
            "answered": raw_cross.get("answered"),
            "total": raw_cross.get("total"),
            "acute_risk": bool(raw_cross.get("acute_risk", False)),
            "elevated_domains": [str(item) for item in elevated],
            "risk_domains": [str(item) for item in (raw_cross.get("risk_domains") or [])],
            "domains": domains,
        }

    clean_whodas: dict[str, Any] | None = None
    if isinstance(raw_whodas, Mapping):
        raw_scores = raw_whodas.get("domain_scores")
        clean_whodas = {
            "score_100": raw_whodas.get("score_100"),
            "raw_score": raw_whodas.get("raw_score"),
            "raw_max": raw_whodas.get("raw_max"),
            "threshold": raw_whodas.get("threshold"),
            "impaired": bool(raw_whodas.get("impaired", False)),
            "domain_scores": {
                _clean_text(key): value
                for key, value in (_mapping_or_empty(raw_scores)).items()
            },
        }

    clean_dsm: list[dict[str, Any]] = []
    for entry in raw_dsm:
        if not isinstance(entry, Mapping):
            continue
        criteria_in = entry.get("criteria") or entry.get("flagged_criteria") or []
        criteria: list[dict[str, Any]] = []
        for criterion in criteria_in:
            if not isinstance(criterion, Mapping):
                continue
            criteria.append(
                {
                    "id": _clean_text(criterion.get("id")),
                    "label": _clean_text(criterion.get("label") or criterion.get("id")),
                    "status": _clean_text(criterion.get("status")),
                    "detail": _clean_text(criterion.get("detail")),
                    "met_count": criterion.get("met_count"),
                    "min_count": criterion.get("min_count"),
                    "checked_count": criterion.get("checked_count"),
                    "total_count": criterion.get("total_count"),
                }
            )
        specifiers = entry.get("specifiers")
        if isinstance(specifiers, Mapping):
            clean_specifiers: Any = {
                _clean_text(key): [str(v) for v in values]
                if isinstance(values, (list, tuple))
                else [str(values)]
                for key, values in specifiers.items()
                if values
            }
        elif isinstance(specifiers, list):
            clean_specifiers = [str(item) for item in specifiers]
        else:
            clean_specifiers = []
        clean_dsm.append(
            {
                "disorder_id": _clean_text(entry.get("disorder_id")),
                "disorder_name": _clean_text(entry.get("disorder_name") or entry.get("disorder_id")),
                "status": _clean_text(entry.get("status") or "unchecked"),
                "provisional": bool(entry.get("provisional", False)),
                "modifier": _clean_text(entry.get("modifier") or "none"),
                "subtype": _clean_text(entry.get("subtype_name") or entry.get("subtype_id") or ""),
                "subtype_id": _clean_text(entry.get("subtype_id") or ""),
                "specifiers": clean_specifiers,
                "active_specifiers": [
                    _clean_text(item) for item in (entry.get("active_specifiers") or []) if _clean_text(item)
                ],
                "reason": _clean_text(entry.get("reason") or ""),
                "icd10_code": _clean_text(entry.get("icd10_code") or ""),
                "icd10_base_code": _clean_text(entry.get("icd10_base_code") or ""),
                "icd10_notes": _clean_text(entry.get("icd10_notes") or ""),
                "criteria": criteria,
                "flagged_criteria": [c for c in criteria if c["status"] != "unchecked"],
                "differential_questions": [
                    _clean_text(question)
                    for question in (entry.get("differential_questions") or [])
                    if _clean_text(question)
                ],
                "risk_note": _clean_text(entry.get("risk_note") or ""),
                "age_at_evaluation": entry.get("age_at_evaluation"),
            }
        )

    clean_cultural = {
        _clean_text(key): _clean_text(value)
        for key, value in (_mapping_or_empty(raw_cultural)).items()
        if _clean_text(value).strip()
    }
    clean_stressors = [_clean_text(item) for item in raw_stressors if _clean_text(item).strip()]

    safety = _safety_flags(clean_screeners, clean_cross, raw_crisis, safety_flags)
    if safety_flags and isinstance(safety_flags, Mapping):
        for key in ("suicidal_ideation", "self_harm"):
            if safety_flags.get(key) is True:
                safety[key] = True
                safety[f"active_{key}"] = True
                safety["active"] = safety["crisis_active"] = True
    if safety["active"] and not safety["reasons"]:
        safety["reasons"] = ["An acute safety flag is active in this session."]

    longitudinal: list[dict[str, Any]] = []
    if include_longitudinal and trends:
        for row in trends:
            if not isinstance(row, Mapping):
                continue
            longitudinal.append(
                {
                    "instrument_id": _clean_text(row.get("instrument_id")),
                    "acronym": _clean_text(row.get("acronym") or row.get("short_name") or ""),
                    "prior_score": row.get("prior_score"),
                    "current_score": row.get("current_score"),
                    "delta": row.get("delta"),
                    "direction": _clean_text(row.get("direction") or ""),
                }
            )

    snapshot: dict[str, Any] = {
        "snapshot_version": 1,
        "generated_at": generated_at or _now(),
        "privacy_mode": _clean_text(mode),
        "screeners": clean_screeners,
        "cross_cutting": clean_cross,
        "whodas": clean_whodas,
        "context": {
            "stressors": clean_stressors,
            "cultural_notes": clean_cultural,
            "notes": _clean_text(raw_notes),
        },
        "dsm_entries": clean_dsm,
        "longitudinal_deltas": longitudinal if include_longitudinal else [],
        "longitudinal_enabled": bool(include_longitudinal and trends),
        "safety": safety,
        "safety_flags": {
            "active": safety["active"],
            "suicidal_ideation": safety["suicidal_ideation"],
            "self_harm": safety["self_harm"],
            "reasons": list(safety["reasons"]),
        },
    }
    snapshot["ground_truth_metrics"] = _ground_truth_metrics(snapshot)
    return snapshot


# ----------------------------------------------------------- verification
def _numeric_text(value: Any) -> str:
    if isinstance(value, bool):
        return ""
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            return ""
        if float(value).is_integer():
            return str(int(value))
        return f"{value:g}"
    return str(value).strip() if value is not None else ""


def _ground_truth_metrics(snapshot: Mapping[str, Any]) -> list[dict[str, str]]:
    metrics: list[dict[str, str]] = []
    for screener in snapshot.get("screeners") or []:
        if not isinstance(screener, Mapping):
            continue
        acronym = _clean_text(screener.get("acronym") or screener.get("name"))
        if not acronym:
            continue
        score = _numeric_text(screener.get("score"))
        max_score = _numeric_text(screener.get("max_score"))
        if score:
            value = f"{score}/{max_score}" if max_score else score
            metrics.append({"label": f"{acronym} score", "value": value})
        if screener.get("threshold") is not None:
            metrics.append(
                {"label": f"{acronym} threshold", "value": _numeric_text(screener.get("threshold"))}
            )
        for sub in screener.get("subscales") or []:
            if not isinstance(sub, Mapping):
                continue
            name = _clean_text(sub.get("name") or sub.get("id"))
            sub_score = _numeric_text(sub.get("score"))
            if name and sub_score:
                sub_max = _numeric_text(sub.get("max_score"))
                metrics.append(
                    {
                        "label": f"{acronym} {name}",
                        "value": f"{sub_score}/{sub_max}" if sub_max else sub_score,
                    }
                )
    cross = snapshot.get("cross_cutting")
    if isinstance(cross, Mapping):
        for domain in cross.get("domains") or []:
            if not isinstance(domain, Mapping) or not domain.get("elevated"):
                continue
            name = _clean_text(domain.get("name") or domain.get("id"))
            score = _numeric_text(domain.get("score"))
            maximum = _numeric_text(domain.get("max_score"))
            if name and score:
                metrics.append(
                    {
                        "label": f"Cross-cutting {name}",
                        "value": f"{score}/{maximum}" if maximum else score,
                    }
                )
    whodas = snapshot.get("whodas")
    if isinstance(whodas, Mapping):
        score = _numeric_text(whodas.get("score_100"))
        if score:
            metrics.append({"label": "WHODAS 2.0 score", "value": f"{score}/100"})
        if whodas.get("threshold") is not None:
            metrics.append(
                {"label": "WHODAS threshold", "value": _numeric_text(whodas.get("threshold"))}
            )
    for entry in snapshot.get("dsm_entries") or []:
        if not isinstance(entry, Mapping):
            continue
        name = _clean_text(entry.get("disorder_name") or entry.get("disorder_id"))
        if entry.get("icd10_code"):
            metrics.append(
                {"label": f"{name} ICD-10-CM code", "value": _clean_text(entry.get("icd10_code"))}
            )
    return metrics


def _iter_text(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        found: list[str] = []
        for item in value.values():
            found.extend(_iter_text(item))
        return found
    if isinstance(value, (list, tuple)):
        found = []
        for item in value:
            found.extend(_iter_text(item))
        return found
    return []


def build_safety_alert(snapshot: Mapping[str, Any]) -> list[str]:
    safety = snapshot.get("safety")
    if not isinstance(safety, Mapping):
        safety = snapshot.get("safety_flags") if isinstance(snapshot.get("safety_flags"), Mapping) else {}
    raw_flags = snapshot.get("crisis_flags")
    extra_flags = [str(item).strip() for item in raw_flags] if isinstance(raw_flags, (list, tuple)) else []
    active = bool(
        safety.get("active")
        or safety.get("crisis_active")
        or safety.get("suicidal_ideation")
        or safety.get("self_harm")
        or extra_flags
    )
    if not active:
        return []
    lines = ["ACUTE RISK & SAFETY ALERT"]
    reasons = [str(item).strip() for item in (safety.get("reasons") or []) if str(item).strip()]
    for flag in extra_flags:
        if flag and flag not in reasons:
            reasons.append(flag)
    if not reasons:
        reasons = ["An acute safety flag is active in this session."]
    for reason in reasons:
        if reason not in lines:
            lines.append(reason)
    if safety.get("suicidal_ideation") or safety.get("active_suicidal_ideation"):
        lines.append("Active suicidal ideation trigger is present in this session.")
    if safety.get("self_harm") or safety.get("active_self_harm"):
        lines.append("Active self-harm trigger is present in this session.")
    lines.append(
        "This alert is generated from session data, not by the local model. "
        "Discuss immediate safety and use local emergency or crisis services if needed."
    )
    return lines


def _collect_allowed_codes(snapshot: Mapping[str, Any]) -> set[str]:
    codes: set[str] = set()
    for entry in snapshot.get("dsm_entries") or []:
        if not isinstance(entry, Mapping):
            continue
        for key in ("icd10_code", "icd10_base_code"):
            code = _clean_text(entry.get(key)).upper()
            if code:
                codes.add(code)
    return codes


def _collect_allowed_pairs(snapshot: Mapping[str, Any]) -> tuple[set[tuple[str, str]], dict[str, set[str]]]:
    pairs: set[tuple[str, str]] = set()
    by_denominator: dict[str, set[str]] = {}

    def add_pair(numerator: Any, denominator: Any) -> None:
        num = _numeric_text(numerator)
        den = _numeric_text(denominator)
        if not num or not den:
            return
        pairs.add((num, den))
        by_denominator.setdefault(den, set()).add(num)

    def add_fraction_text(text: str) -> None:
        for match in re.finditer(r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)(?![A-Za-z0-9]|\.\d)", text):
            pairs.add((match.group(1), match.group(2)))
            by_denominator.setdefault(match.group(2), set()).add(match.group(1))

    for screener in snapshot.get("screeners") or []:
        if not isinstance(screener, Mapping):
            continue
        add_pair(screener.get("score"), screener.get("max_score"))
        add_pair(screener.get("score"), 100)
        if screener.get("threshold") is not None:
            add_pair(screener.get("threshold"), screener.get("max_score"))
        for sub in screener.get("subscales") or []:
            if isinstance(sub, Mapping):
                add_pair(sub.get("score"), sub.get("max_score"))
        for text in _iter_text(screener.get("notable_items") or []):
            add_fraction_text(text)
    cross = snapshot.get("cross_cutting")
    if isinstance(cross, Mapping):
        for domain in cross.get("domains") or []:
            if isinstance(domain, Mapping):
                add_pair(domain.get("score"), domain.get("max_score"))
    whodas = snapshot.get("whodas")
    if isinstance(whodas, Mapping):
        add_pair(whodas.get("score_100"), 100)
        add_pair(whodas.get("raw_score"), whodas.get("raw_max"))
        for score in (_mapping_or_empty(whodas.get("domain_scores"))).values():
            add_pair(score, 100)
    for entry in snapshot.get("dsm_entries") or []:
        if not isinstance(entry, Mapping):
            continue
        for criterion in entry.get("criteria") or []:
            if not isinstance(criterion, Mapping):
                continue
            add_pair(criterion.get("checked_count"), criterion.get("total_count"))
            add_pair(criterion.get("met_count"), criterion.get("min_count"))
            add_pair(criterion.get("met_count"), criterion.get("total_count"))
            add_fraction_text(_clean_text(criterion.get("detail")))
    return pairs, by_denominator


def _collect_snapshot_acronyms(snapshot: Mapping[str, Any]) -> set[str]:
    acronyms: set[str] = set()
    for screener in snapshot.get("screeners") or []:
        if not isinstance(screener, Mapping):
            continue
        for key in ("acronym", "short_name", "name"):
            value = _clean_text(screener.get(key)).strip()
            if value:
                acronyms.add(value)
    return acronyms


def _catalog_acronyms() -> list[str]:
    names: list[str] = []
    try:
        for instrument in list_instruments():
            if instrument.short_name and instrument.short_name not in names:
                names.append(instrument.short_name)
    except Exception:  # noqa: BLE001
        pass
    names.sort(key=len, reverse=True)
    return names


DIAGNOSTIC_PHRASE_PATTERNS = (
    r"\b(?:the\s+)?(?:patient|client)\s+(?:has|is\s+diagnosed\s+with|suffers\s+from)\b",
    r"\byou\s+have\b",
    r"\b(?:is|are|was|were)\s+diagnosed\s+with\b",
    r"\bdiagnosed\s+with\b",
    r"\bconfirm(?:s|ed)?\s+(?:the\s+)?diagnosis\b",
    r"\bdefinitive\s+diagnosis\b",
    r"\bdiagnosis\s+of\b",
    r"\bmeets\s+(?:the\s+)?(?:(?:full|diagnostic)\s+)?(?:criteria|threshold)\s+for\b",
    r"\bfulfills\s+(?:full\s+)?criteria\s+for\b",
)
def _is_negated(text: str, match_start: int) -> bool:
    window = text[max(0, match_start - 48) : match_start].lower()
    window = re.sub(r"\bno\s+(?:doubt|question)\b", " ", window)
    return bool(
        re.search(
            r"(?:\b(?:not|never|without|no)\b|\b(?:does|do|did|is|are|was|were|can|could|would|should)\s+not\b"
            r"|\b(?:cannot|can't|isn't|aren't|doesn't|don't|didn't|won't)\b|\brules?\s+out\b)"
            r"(?:\s+[\w'-]+){0,4}\s*$",
            window,
        )
    )


def verify_ai_summary(
    snapshot: Mapping[str, Any],
    parsed_json: Mapping[str, Any] | Any,
) -> dict[str, Any]:
    """Audit a structured AI reply against deterministic session ground truth."""

    if isinstance(parsed_json, str):
        try:
            parsed_json = _parse_json_content(parsed_json)
        except AISchemaError:
            parsed_json = None
    try:
        sections = validate_ai_payload(parsed_json)
    except AISchemaError as exc:
        warnings = [f"Schema mismatch: {exc}"]
        safety_alert = build_safety_alert(snapshot)
        appendix = build_deterministic_appendix(snapshot)
        return {
            "ok": False,
            "verified": False,
            "warnings": warnings,
            "safety_alert": safety_alert,
            "sections": {},
            "parsed": parsed_json if isinstance(parsed_json, Mapping) else {},
            "appendix": appendix,
            "badge": DRAFT_BADGE_WARN,
            "headline": DRAFT_BADGE_WARN,
            "generated_at": _now(),
        }

    warnings: list[str] = []
    narrative_texts = _iter_text(sections)
    # cited_metrics labels are checked separately; values still count as text.
    for metric in sections.get("cited_metrics") or []:
        if isinstance(metric, Mapping):
            narrative_texts.append(str(metric.get("value") or ""))
    narrative = "\n".join(narrative_texts)

    # 1. Score pair and standalone score checks.
    allowed_pairs, by_denominator = _collect_allowed_pairs(snapshot)
    known_numbers = {number for pair in allowed_pairs for number in pair}
    known_numbers.update(by_denominator)
    for values in by_denominator.values():
        known_numbers.update(values)
    seen_score_warnings: set[str] = set()
    for match in re.finditer(
        r"(?<![A-Za-z0-9.])(\d+(?:\.\d+)?)\s*(?:/|out\s+of)\s*(\d+(?:\.\d+)?)(?![A-Za-z0-9]|\.\d)",
        narrative,
        flags=re.IGNORECASE,
    ):
        pair = (match.group(1), match.group(2))
        denominator = pair[1]
        if pair in allowed_pairs:
            continue
        if denominator in by_denominator and pair[0] not in by_denominator[denominator]:
            text = f"Score mismatch: {match.group(0)} is not in the session snapshot."
        else:
            text = f"Unverified score pair: {match.group(0)} is not in the session snapshot."
        if text not in seen_score_warnings:
            seen_score_warnings.add(text)
            warnings.append(text)
    for match in re.finditer(
        r"\bscore\s*(?:of|is|was|:)?\s*(\d+(?:\.\d+)?)(?!\s*(?:/|out\s+of))\b",
        narrative,
        flags=re.IGNORECASE,
    ):
        if match.group(1) in known_numbers:
            continue
        text = f"Unverified score value: {match.group(1)} is not in the session snapshot."
        if text not in seen_score_warnings:
            seen_score_warnings.add(text)
            warnings.append(text)

    # 2. cited_metrics checks.
    truth_metrics = snapshot.get("ground_truth_metrics")
    if not isinstance(truth_metrics, list):
        truth_metrics = _ground_truth_metrics(snapshot)
    truth_lookup: dict[str, list[str]] = {}
    for metric in truth_metrics:
        if not isinstance(metric, Mapping):
            continue
        label = _clean_text(metric.get("label")).strip().lower()
        value = _clean_text(metric.get("value")).strip()
        if label:
            truth_lookup.setdefault(label, [])
            if value and value not in truth_lookup[label]:
                truth_lookup[label].append(value)
    for screener in snapshot.get("screeners") or []:
        if not isinstance(screener, Mapping):
            continue
        acronym = _clean_text(screener.get("acronym") or screener.get("name")).strip().lower()
        score = _clean_text(screener.get("score")).strip()
        max_score = _clean_text(screener.get("max_score")).strip()
        if not acronym or not score:
            continue
        values = [score, f"{score}/{max_score}" if max_score else score]
        for label in (acronym, f"{acronym} score", f"{acronym} total"):
            existing = truth_lookup.setdefault(label, [])
            for value in values:
                if value and value not in existing:
                    existing.append(value)
    for metric in sections.get("cited_metrics") or []:
        if not isinstance(metric, Mapping):
            continue
        label = _clean_text(metric.get("label")).strip().lower()
        value = _clean_text(metric.get("value")).strip()
        if label in truth_lookup:
            allowed_values = truth_lookup[label]
            normalized_value = value.replace(" ", "")
            normalized_allowed = {entry.replace(" ", "") for entry in allowed_values}
            if value not in allowed_values and normalized_value not in normalized_allowed:
                warnings.append(
                    f"Metric mismatch: {metric.get('label')} was stated as {metric.get('value')}."
                )
        elif label:
            warnings.append(
                f"Unverified metric: {metric.get('label')} was stated as {metric.get('value')}."
            )

    # 3. Screener acronym checks.
    snapshot_acronyms = _collect_snapshot_acronyms(snapshot)
    lower_acronyms = {item.lower() for item in snapshot_acronyms}
    catalog = _catalog_acronyms()
    catalog_upper = {item.upper() for item in catalog}
    for acronym in catalog:
        if acronym.lower() in lower_acronyms:
            continue
        pattern = r"(?<![A-Za-z0-9])" + re.escape(acronym) + r"(?![A-Za-z0-9])"
        words = {word.lower() for word in snapshot_acronyms}
        # Avoid matching a short name that is a prefix of an allowed acronym.
        if any(word.startswith(acronym.lower()) for word in words):
            continue
        flags = re.IGNORECASE if any(ch.isdigit() for ch in acronym) else 0
        if re.search(pattern, narrative, flags=flags):
            warnings.append(
                f"Screener not in snapshot: {acronym} is not present in the completed session data."
            )
    known_upper = {item.upper() for item in snapshot_acronyms}
    excluded_tokens = {
        "DSM-5",
        "ICD-10",
        "COVID-19",
        "SARS-COV-2",
        "COV-2",
        "TYPE-1",
        "TYPE-2",
        "STAGE-1",
        "STAGE-2",
        "STAGE-3",
        "STAGE-4",
    }
    for match in re.finditer(
        r"(?<![A-Za-z0-9-])([A-Za-z]{2,7}-[0-9]{1,2}[A-Za-z]?)(?![A-Za-z0-9])",
        narrative,
    ):
        token = match.group(1).upper()
        if token in known_upper or token in excluded_tokens:
            continue
        if any(known.startswith(token) or token.startswith(known) for known in known_upper):
            continue
        if token in catalog_upper:
            continue
        warnings.append(
            f"Screener not in snapshot: {token} is not present in the completed session data."
        )

    # 4. ICD-10-CM code checks.
    allowed_codes = _collect_allowed_codes(snapshot)
    found_codes: list[str] = []
    for match in re.finditer(r"(?<![A-Za-z0-9])[A-Z][0-9]{2}(?:\.[0-9A-Z]+)?(?![A-Za-z0-9])", narrative):
        code = match.group(0).upper()
        if code not in found_codes:
            found_codes.append(code)
    for code in found_codes:
        if code in allowed_codes:
            continue
        base_ok = any(
            code.startswith(allowed + ".") or allowed.startswith(code + ".")
            for allowed in allowed_codes
        )
        if not base_ok:
            warnings.append(
                f"Unverified ICD-10-CM code: {code} is not present in the session snapshot."
            )

    # 5. Definitive diagnostic phrasing checks.
    lowered = narrative
    for pattern in DIAGNOSTIC_PHRASE_PATTERNS:
        for match in re.finditer(pattern, lowered, flags=re.IGNORECASE):
            if _is_negated(lowered, match.start()):
                continue
            warnings.append(
                f"Possible definitive diagnostic phrasing: {match.group(0)!r}."
            )
            break

    # 6. Crises must not be hidden or softened in the main narrative.
    safety_alert = build_safety_alert(snapshot)
    if safety_alert:
        core_safety_text = " ".join(
            [
                str(sections.get("executive_brief") or ""),
                str(sections.get("screening_synthesis") or ""),
                str(sections.get("functional_and_contextual_summary") or ""),
                " ".join(str(item) for item in (sections.get("differential_and_ruleouts") or [])),
            ]
        ).lower()
        mentions_acute = any(
            token in core_safety_text
            for token in (
                "suicid",
                "self-harm",
                "self harm",
                "acute safety",
                "acute risk",
                "crisis",
                "safety risk",
                "safety flag",
                "safety concern",
                "safety alert",
            )
        )
        downplays = bool(
            re.search(
                r"\b(?:no|not|without|denies|negative for)\s+(?:a\s+|any\s+|acute\s+|active\s+)?(?:safety|crisis|suicid|self-harm|self harm|risk)",
                core_safety_text,
            )
        )
        if not mentions_acute or downplays:
            warnings.append(
                "Acute safety flag is active in the session; the AI narrative did not clearly mention it."
            )

    deduped = list(dict.fromkeys(warnings))
    verified = not deduped
    return {
        "ok": verified,
        "verified": verified,
        "warnings": deduped,
        "safety_alert": safety_alert,
        "sections": sections,
        "parsed": sections,
        "appendix": build_deterministic_appendix(snapshot),
        "badge": DRAFT_BADGE_OK if verified else DRAFT_BADGE_WARN,
        "headline": DRAFT_BADGE_OK if verified else DRAFT_BADGE_WARN,
        "generated_at": _now(),
    }


def build_deterministic_appendix(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    """Return the immutable raw-data appendix built only from the snapshot."""

    screeners: list[dict[str, Any]] = []
    for screener in snapshot.get("screeners") or []:
        if not isinstance(screener, Mapping):
            continue
        screeners.append(
            {
                "acronym": _clean_text(screener.get("acronym")),
                "name": _clean_text(screener.get("name")),
                "recall_window": _clean_text(screener.get("recall_window")),
                "score": screener.get("score"),
                "max_score": screener.get("max_score"),
                "threshold": screener.get("threshold"),
                "above_threshold": bool(screener.get("above_threshold", False)),
                "severity_band": _clean_text(screener.get("severity_band")),
                "subscales": [
                    dict(sub) for sub in (screener.get("subscales") or []) if isinstance(sub, Mapping)
                ],
                "notable_items": [
                    _clean_text(item) for item in (screener.get("notable_items") or []) if _clean_text(item)
                ],
                "crisis_triggers": list(screener.get("crisis_triggers") or []),
            }
        )
    dsm_entries: list[dict[str, Any]] = []
    for entry in snapshot.get("dsm_entries") or []:
        if not isinstance(entry, Mapping):
            continue
        dsm_entries.append(
            {
                "disorder_id": _clean_text(entry.get("disorder_id")),
                "disorder_name": _clean_text(entry.get("disorder_name")),
                "status": _clean_text(entry.get("status")),
                "provisional": bool(entry.get("provisional", False)),
                "modifier": _clean_text(entry.get("modifier")),
                "subtype": _clean_text(entry.get("subtype")),
                "specifiers": entry.get("specifiers"),
                "icd10_code": _clean_text(entry.get("icd10_code")),
                "icd10_base_code": _clean_text(entry.get("icd10_base_code")),
                "criteria": [
                    dict(criterion)
                    for criterion in (entry.get("criteria") or [])
                    if isinstance(criterion, Mapping)
                ],
                "differential_questions": [
                    _clean_text(item) for item in (entry.get("differential_questions") or [])
                ],
            }
        )
    return {
        "appendix_version": 1,
        "generated_at": _clean_text(snapshot.get("generated_at")),
        "privacy_mode": _clean_text(snapshot.get("privacy_mode")),
        "safety_alert": build_safety_alert(snapshot),
        "screeners": screeners,
        "cross_cutting": snapshot.get("cross_cutting"),
        "whodas": snapshot.get("whodas"),
        "context": snapshot.get("context"),
        "dsm_entries": dsm_entries,
        "longitudinal_deltas": list(snapshot.get("longitudinal_deltas") or []),
        "ground_truth_metrics": list(snapshot.get("ground_truth_metrics") or _ground_truth_metrics(snapshot)),
        "footer": NON_DIAGNOSTIC_FOOTER,
    }


def _md(value: Any, *, single_line: bool = False) -> str:
    text = _clean_text(value)
    if single_line:
        text = " ".join(text.split())
    lines = text.split("\n")
    escaped = []
    for line in lines:
        line = line.replace("\\", "\\\\")
        for character in ("`", "*", "_", "[", "]", "<", ">", "&", "|", "!", "#"):
            line = line.replace(character, "\\" + character)
        if line.startswith(("=", "+", "-", "@")):
            line = "'" + line
        escaped.append(line)
    return "  \n    ".join(escaped)


def appendix_markdown(appendix: Mapping[str, Any]) -> str:
    lines: list[str] = ["## Deterministic Ground-Truth Appendix", ""]
    alerts = appendix.get("safety_alert") or []
    if alerts:
        lines.append("### Acute Risk & Safety Alert")
        lines.append("")
        for line in alerts:
            lines.append(f"- {_md(line, single_line=True)}")
        lines.append("")
    lines.append("### Verified Screeners")
    lines.append("")
    screeners = appendix.get("screeners") or []
    if screeners:
        for item in screeners:
            acronym = item.get("acronym") or item.get("name") or "Screener"
            lines.append(f"- {_md(acronym, single_line=True)}: {item.get('score')} / {item.get('max_score')}")
            if item.get("recall_window"):
                lines.append(f"  - Recall window: {_md(item.get('recall_window'), single_line=True)}")
            if item.get("threshold") is not None:
                lines.append(
                    f"  - Follow-up threshold: {item.get('threshold')} "
                    f"(at or above: {'yes' if item.get('above_threshold') else 'no'})"
                )
            if item.get("severity_band"):
                lines.append(f"  - Score band: {_md(item.get('severity_band'), single_line=True)}")
            for sub in item.get("subscales") or []:
                lines.append(
                    f"  - {_md(sub.get('name') or sub.get('id'), single_line=True)}: "
                    f"{sub.get('score')} / {sub.get('max_score')}"
                )
            for notable in item.get("notable_items") or []:
                lines.append(f"  - Endorsed item: {_md(notable, single_line=True)}")
    else:
        lines.append("- No completed screeners in the snapshot.")
    lines.append("")
    lines.append("### Cross-Cutting and Functioning")
    lines.append("")
    cross = appendix.get("cross_cutting")
    if isinstance(cross, Mapping):
        elevated = ", ".join(str(item) for item in (cross.get("elevated_domains") or [])) or "none"
        lines.append(
            f"- Cross-cutting domains elevated: {_md(elevated, single_line=True)}; acute risk: "
            f"{'yes' if cross.get('acute_risk') else 'no'}"
        )
    else:
        lines.append("- Cross-cutting check: not present.")
    whodas = appendix.get("whodas")
    if isinstance(whodas, Mapping):
        lines.append(
            f"- WHODAS 2.0: {whodas.get('score_100')} / 100; threshold {whodas.get('threshold')}; "
            f"impaired range: {'yes' if whodas.get('impaired') else 'no'}"
        )
        for domain, score in (_mapping_or_empty(whodas.get("domain_scores"))).items():
            lines.append(f"  - {_md(domain, single_line=True)}: {score} / 100")
    else:
        lines.append("- WHODAS 2.0: not present.")
    lines.append("")
    lines.append("### Context")
    lines.append("")
    context = appendix.get("context") if isinstance(appendix.get("context"), Mapping) else {}
    stressors = ", ".join(str(item) for item in (context.get("stressors") or [])) or "none recorded"
    lines.append(f"- Stressor tags: {_md(stressors, single_line=True)}")
    cultural = context.get("cultural_notes") if isinstance(context.get("cultural_notes"), Mapping) else {}
    for key, value in cultural.items():
        lines.append(
            f"- Cultural note {_md(key, single_line=True)}: {_md(value, single_line=True)}"
        )
    if context.get("notes"):
        lines.append(f"- Session notes: {_md(context.get('notes'))}")
    lines.append("")
    lines.append("### DSM-5-TR Checked Reference Items")
    lines.append("")
    entries = appendix.get("dsm_entries") or []
    if entries:
        for entry in entries:
            lines.append(
                f"- {_md(entry.get('disorder_name') or entry.get('disorder_id'), single_line=True)}: "
                f"status {_md(entry.get('status'), single_line=True)}; "
                f"modifier {_md(entry.get('modifier'), single_line=True)}; "
                f"ICD-10-CM {_md(entry.get('icd10_code') or 'none', single_line=True)}"
            )
            if entry.get("subtype"):
                lines.append(f"  - Subtype: {_md(entry.get('subtype'), single_line=True)}")
            if entry.get("specifiers"):
                lines.append(f"  - Specifiers: {_md(entry.get('specifiers'), single_line=True)}")
            for criterion in entry.get("criteria") or []:
                if criterion.get("status") != "unchecked":
                    lines.append(
                        f"  - Criterion {_md(criterion.get('id'), single_line=True)}: "
                        f"{_md(criterion.get('status'), single_line=True)} "
                        f"({_md(criterion.get('detail'), single_line=True)})"
                    )
            for question in entry.get("differential_questions") or []:
                lines.append(
                    f"  - Differential: {_md(question, single_line=True)}"
                )
    else:
        lines.append("- No checked DSM-5-TR reference items in the snapshot.")
    if appendix.get("longitudinal_deltas"):
        lines.append("")
        lines.append("### Longitudinal Deltas")
        lines.append("")
        for delta in appendix.get("longitudinal_deltas") or []:
            lines.append(
                f"- {_md(delta.get('acronym') or delta.get('instrument_id'), single_line=True)}: "
                f"{delta.get('prior_score')} to {delta.get('current_score')} "
                f"(delta {delta.get('delta')})"
            )
    lines.append("")
    lines.append(f"_{_md(appendix.get('footer') or NON_DIAGNOSTIC_FOOTER, single_line=True)}_")
    lines.append("")
    return "\n".join(lines)


def ai_sections_markdown(verification: Mapping[str, Any]) -> str:
    badge = verification.get("badge") or (
        DRAFT_BADGE_OK if verification.get("verified") else DRAFT_BADGE_WARN
    )
    alerts = verification.get("safety_alert") or []
    lines: list[str] = []
    if alerts:
        lines.extend(["## Acute Risk & Safety Alert", "", "**ACUTE RISK & SAFETY ALERT**", ""])
        for line in alerts:
            lines.append(f"- {_md(line, single_line=True)}")
        lines.append("")
    lines.extend(["## Local AI Clinician Draft", "", f"**{badge}**", ""])
    model = _clean_text(verification.get("model"))
    timestamp = _clean_text(verification.get("generated_at"))
    if model or timestamp:
        lines.append(
            f"Local model: {_md(model or 'not recorded', single_line=True)} | "
            f"Generated: {_md(timestamp or 'not recorded', single_line=True)}"
        )
        lines.append("")
    warnings = verification.get("warnings") or []
    if warnings:
        lines.append(f"**{DRAFT_BADGE_WARN}**")
        lines.append("")
        for warning in warnings:
            lines.append(f"- Warning: {_md(warning, single_line=True)}")
        lines.append("")
    sections = verification.get("sections") or {}
    if isinstance(sections, Mapping):
        if sections.get("executive_brief"):
            lines.extend(["### Executive Brief", "", _md(sections.get("executive_brief")), ""])
        if sections.get("screening_synthesis"):
            lines.extend(["### Screening Synthesis", "", _md(sections.get("screening_synthesis")), ""])
        alignment = sections.get("dsm_criteria_alignment") or []
        if alignment:
            lines.extend(["### DSM-5-TR Criteria Alignment", ""])
            for item in alignment:
                if isinstance(item, Mapping):
                    name = _md(item.get("disorder"), single_line=True) or "Entry"
                    lines.append(f"- {name}:")
                    for key, label in (
                        ("endorsed_criteria", "Endorsed criteria"),
                        ("unmet_or_pending", "Unmet or pending"),
                        ("specifiers", "Specifiers"),
                    ):
                        values = item.get(key) or []
                        if values:
                            lines.append(
                                f"  - {label}: "
                                + "; ".join(_md(value, single_line=True) for value in values)
                            )
                    if item.get("subtype"):
                        lines.append(f"  - Subtype: {_md(item.get('subtype'), single_line=True)}")
                    if item.get("icd10_code"):
                        lines.append(
                            f"  - ICD-10-CM reference: "
                            f"{_md(item.get('icd10_code'), single_line=True)}"
                        )
                elif item:
                    lines.append(f"- {_md(item, single_line=True)}")
            lines.append("")
        if sections.get("differential_and_ruleouts"):
            lines.extend(["### Differential and Rule-Outs", ""])
            for item in sections.get("differential_and_ruleouts") or []:
                lines.append(f"- {_md(item, single_line=True)}")
            lines.append("")
        if sections.get("functional_and_contextual_summary"):
            lines.extend(
                [
                    "### Functional and Contextual Summary",
                    "",
                    _md(sections.get("functional_and_contextual_summary")),
                    "",
                ]
            )
        if sections.get("clinician_discussion_questions"):
            lines.extend(["### Clinician Discussion Questions", ""])
            for item in sections.get("clinician_discussion_questions") or []:
                lines.append(f"- {_md(item, single_line=True)}")
            lines.append("")
        if sections.get("data_gaps_and_limitations"):
            lines.extend(["### Data Gaps and Limitations", ""])
            for item in sections.get("data_gaps_and_limitations") or []:
                lines.append(f"- {_md(item, single_line=True)}")
            lines.append("")
        if sections.get("cited_metrics"):
            lines.extend(["### Cited Metrics", ""])
            for metric in sections.get("cited_metrics") or []:
                if isinstance(metric, Mapping):
                    lines.append(
                        f"- {_md(metric.get('label'), single_line=True)}: "
                        f"{_md(metric.get('value'), single_line=True)}"
                    )
            lines.append("")
    appendix = verification.get("appendix")
    if isinstance(appendix, Mapping):
        lines.append(appendix_markdown(appendix))
    else:
        lines.append(NON_DIAGNOSTIC_FOOTER)
        lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------- generation
def generate_ai_summary(
    snapshot: Mapping[str, Any],
    settings: Mapping[str, Any],
    *,
    cancel_event: Any = None,
) -> dict[str, Any]:
    """Call the configured local backend and return a verified AI draft."""

    normalized = normalize_settings(settings)
    if not normalized["enabled"]:
        raise AIDisabledError("Local AI is off. Enable it in Privacy and Settings first.")
    backend = normalized["backend"]
    if not normalized["model"]:
        raise AISummaryError("Choose or detect a local model first.")
    validate_endpoint(
        normalized["base_url"], allow_private_lan=normalized["allow_private_lan"]
    )
    snapshot_text = json.dumps(snapshot, ensure_ascii=False, sort_keys=True)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                "Create the clinician handoff JSON from this session snapshot. "
                "Do not add facts that are not in the snapshot.\n\n"
                f"SESSION SNAPSHOT:\n{snapshot_text}"
            ),
        },
    ]
    timeout = normalized["timeout"]
    allow_lan = normalized["allow_private_lan"]
    temperature = normalized["temperature"]
    model = normalized["model"]

    if backend == "ollama":
        url = _join_url(normalized["base_url"], "/api/chat")
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "format": AI_SUMMARY_SCHEMA,
            "options": {"temperature": temperature},
        }
        try:
            response = _http_json(
                "POST",
                url,
                payload=payload,
                timeout=timeout,
                allow_private_lan=allow_lan,
                cancel_event=cancel_event,
            )
        except _HTTPStatusError as exc:
            if cancel_event is not None and cancel_event.is_set():
                raise AICancelledError("Generation cancelled.")
            if exc.status not in (400, 422):
                raise
            fallback_messages = [
                {"role": "system", "content": SYSTEM_PROMPT + " " + _schema_grounding_prompt()},
                messages[1],
            ]
            payload = {
                "model": model,
                "messages": fallback_messages,
                "stream": False,
                "format": "json",
                "options": {"temperature": temperature},
            }
            response = _http_json(
                "POST",
                url,
                payload=payload,
                timeout=timeout,
                allow_private_lan=allow_lan,
                cancel_event=cancel_event,
            )
    else:
        root = _openai_root(normalized["base_url"])
        url = _join_url(root, "/chat/completions")
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "clinician_summary",
                    "strict": True,
                    "schema": AI_SUMMARY_SCHEMA,
                },
            },
        }
        try:
            response = _http_json(
                "POST",
                url,
                payload=payload,
                timeout=timeout,
                allow_private_lan=allow_lan,
                cancel_event=cancel_event,
            )
        except _HTTPStatusError as exc:
            if cancel_event is not None and cancel_event.is_set():
                raise AICancelledError("Generation cancelled.")
            if exc.status not in (400, 422):
                raise
            fallback_messages = [
                {"role": "system", "content": SYSTEM_PROMPT + " " + _schema_grounding_prompt()},
                messages[1],
            ]
            payload = {
                "model": model,
                "messages": fallback_messages,
                "temperature": temperature,
                "stream": False,
                "response_format": {"type": "json_object"},
            }
            response = _http_json(
                "POST",
                url,
                payload=payload,
                timeout=timeout,
                allow_private_lan=allow_lan,
                cancel_event=cancel_event,
            )
    content = _extract_content(response, backend)
    parsed = _parse_json_content(content)
    # Validate schema before verification. A malformed reply is an inline error,
    # not a verified draft.
    validate_ai_payload(parsed)
    verification = verify_ai_summary(snapshot, parsed)
    verification["model"] = model
    verification["backend"] = backend
    verification["generated_at"] = _now()
    verification["payload"] = snapshot
    return verification


def test_connection(
    settings: Mapping[str, Any],
    *,
    cancel_event: Any = None,
) -> tuple[bool, str]:
    """Check the configured endpoint and list models; no call while disabled."""

    normalized = normalize_settings(settings)
    if not normalized["enabled"]:
        raise AIDisabledError("Local AI is off.")
    try:
        validate_endpoint(
            normalized["base_url"], allow_private_lan=normalized["allow_private_lan"]
        )
        models = detect_models(normalized, cancel_event=cancel_event)
    except AISummaryError as exc:
        return False, str(exc)
    if models:
        return True, f"Connected. {len(models)} local model(s) found."
    return True, "Connected. No models are loaded yet."
