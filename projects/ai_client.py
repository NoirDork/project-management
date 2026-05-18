"""
OpenAI-compatible Chat Completions API for task suggestions.
Configure OPENAI_API_KEY, OPENAI_API_BASE, OPENAI_MODEL in settings or env.
"""
import json
import re
import ssl
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from django.conf import settings


def _get_setting(name: str, default: str = "") -> str:
    v = getattr(settings, name, None)
    if v is None:
        return default
    s = str(v).strip()
    return s if s else default


def _extract_json_object(text: str) -> Dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


def _normalize_result(data: Dict[str, Any]) -> Dict[str, Any]:
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    checklist = data.get("checklist") or []
    subtasks = data.get("subtasks") or []
    if not isinstance(checklist, list):
        checklist = []
    if not isinstance(subtasks, list):
        subtasks = []
    checklist = [str(x).strip() for x in checklist if str(x).strip()]
    subtasks = [str(x).strip() for x in subtasks if str(x).strip()]
    return {
        "title": title,
        "description": description,
        "checklist": checklist,
        "subtasks": subtasks,
    }


def _browser_headers(api_base: str) -> Dict[str, str]:
    # Cloudflare and similar WAFs often block requests with User-Agent: Python-urllib/*
    ua = getattr(settings, "OPENAI_USER_AGENT", None) or (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
    h: Dict[str, str] = {
        "User-Agent": ua,
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if api_base:
        try:
            p = urlparse(api_base if "://" in api_base else f"https://{api_base}")
            if p.scheme and p.netloc:
                h["Origin"] = f"{p.scheme}://{p.netloc}"
                h["Referer"] = f"{p.scheme}://{p.netloc}/"
        except Exception:
            pass
    return h


def _auth_header_for_mode(api_key: str, mode: str) -> Dict[str, str]:
    if mode == "raw":
        return {"Authorization": api_key}
    if mode == "x_api_key":
        return {"X-API-Key": api_key}
    return {"Authorization": f"Bearer {api_key}"}


def _auth_modes_for_key(api_key: str) -> List[str]:
    configured = getattr(settings, "OPENAI_AUTH_MODE", "auto") or "auto"
    if configured not in ("auto", ""):
        return [configured]
    if api_key.startswith("cpa_"):
        return ["raw", "bearer"]
    return ["bearer", "raw"]


def suggest_task_fields(
    brief: str,
    project_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Call chat completions API and return dict with title, description, checklist, subtasks.
    Raises ValueError on configuration or API errors.
    """
    api_key = _get_setting("OPENAI_API_KEY", "")
    if not api_key:
        raise ValueError("OPENAI_API_KEY is not configured.")

    api_base = _get_setting("OPENAI_API_BASE", "https://api.openai.com/v1")
    model = _get_setting("OPENAI_MODEL", "")
    if not model:
        raise ValueError("OPENAI_MODEL is not set in settings or environment.")

    url = api_base.rstrip("/") + "/chat/completions"
    timeout_raw = getattr(settings, "OPENAI_TIMEOUT", 90)
    try:
        timeout = int(timeout_raw)
    except (TypeError, ValueError):
        timeout = 90

    system = (
        "You are a project management assistant. "
        "Reply with a single JSON object only, no markdown fences. "
        "Schema: "
        '{"title": string, "description": string, "checklist": string[], "subtasks": string[]}. '
        '"title" is a concise task title. '
        '"description" is 2-6 sentences in plain text. '
        '"checklist" has 3-8 short actionable checklist lines. '
        '"subtasks" has 2-6 distinct subtask titles (child work items). '
        "Use the same language as the user's brief."
    )
    user_msg = f"Brief idea:\n{brief}\n"
    if project_name:
        user_msg += f"\nProject context name: {project_name}\n"

    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.6,
    }
    use_json_fmt = getattr(settings, "OPENAI_USE_JSON_RESPONSE_FORMAT", True) is True
    if use_json_fmt:
        payload["response_format"] = {"type": "json_object"}

    ctx = ssl.create_default_context()
    base_h = _browser_headers(api_base)

    def do_request(body_dict: Dict[str, Any], req_headers: Dict[str, str]) -> str:
        body = json.dumps(body_dict).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace") if e.fp else ""
            raise ValueError(f"API HTTP {e.code}: {err_body[:800]}") from e
        except urllib.error.URLError as e:
            raise ValueError(f"API connection error: {e}") from e

    def run_payload(body_dict: Dict[str, Any]) -> str:
        last_err: Optional[ValueError] = None
        for auth_mode in _auth_modes_for_key(api_key):
            merged = dict(base_h)
            merged.update(_auth_header_for_mode(api_key, auth_mode))
            merged["Content-Type"] = "application/json"
            try:
                return do_request(body_dict, merged)
            except ValueError as e:
                last_err = e
                err_s = str(e)
                if "401" in err_s or "403" in err_s:
                    continue
                raise
        if last_err:
            raise last_err
        raise ValueError("API request failed")

    try:
        raw = run_payload(payload)
    except ValueError:
        if use_json_fmt and "response_format" in payload:
            retry_payload = dict(payload)
            retry_payload.pop("response_format", None)
            raw = run_payload(retry_payload)
        else:
            raise

    try:
        api_json = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError("Invalid JSON from API response") from e

    choices = api_json.get("choices") or []
    if not choices:
        raise ValueError("API returned no choices")
    message = (choices[0].get("message") or {}).get("content") or ""
    message = message.strip()
    if not message:
        raise ValueError("Empty message content from API")

    try:
        parsed = _extract_json_object(message)
    except json.JSONDecodeError:
        m = re.search(r"\{[\s\S]*\}", message)
        if not m:
            raise ValueError("Could not parse JSON from model output")
        parsed = json.loads(m.group(0))

    return _normalize_result(parsed)
