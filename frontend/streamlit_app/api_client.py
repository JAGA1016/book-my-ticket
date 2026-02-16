from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping


def get_api_base_url() -> str:
    """
    Single source of truth for Streamlit -> API base URL.

    Configure via environment:
      - API_BASE_URL=http://localhost:8000
    """

    base = os.getenv("API_BASE_URL", "http://localhost:8000").strip()
    if not base:
        base = "http://localhost:8000"
    return base.rstrip("/")


@dataclass(frozen=True)
class APIError(Exception):
    status_code: int
    detail: str
    body: Any | None = None

    def __str__(self) -> str:  # pragma: no cover
        return f"APIError({self.status_code}): {self.detail}"


class APIClient:
    def __init__(self, base_url: str | None = None, token: str | None = None, timeout_seconds: float = 20.0):
        self.base_url = (base_url or get_api_base_url()).rstrip("/")
        self.token = token
        self.timeout_seconds = float(timeout_seconds)

    def with_token(self, token: str | None) -> "APIClient":
        return APIClient(base_url=self.base_url, token=token, timeout_seconds=self.timeout_seconds)

    def _build_url(self, path: str, params: Mapping[str, Any] | None) -> str:
        if not path.startswith("/"):
            path = "/" + path
        url = self.base_url + path
        if params:
            clean_params: dict[str, Any] = {k: v for k, v in params.items() if v is not None}
            query = urllib.parse.urlencode(clean_params, doseq=True)
            if query:
                url = url + "?" + query
        return url

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        json_body: Any | None = None,
        token: str | None = None,
    ) -> Any:
        url = self._build_url(path, params)

        headers = {
            "Accept": "application/json",
        }
        active_token = token if token is not None else self.token
        if active_token:
            headers["Authorization"] = f"Bearer {active_token}"

        data: bytes | None = None
        if json_body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(json_body, default=str).encode("utf-8")

        req = urllib.request.Request(url=url, data=data, headers=headers, method=method.upper())

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                raw = resp.read().decode("utf-8") if resp.readable() else ""
                if not raw:
                    return None
                try:
                    return json.loads(raw)
                except json.JSONDecodeError:
                    return raw
        except urllib.error.HTTPError as e:
            raw = None
            try:
                raw = e.read().decode("utf-8")
            except Exception:
                raw = None

            body: Any | None = None
            detail = e.reason if isinstance(e.reason, str) else "Request failed"
            if raw:
                try:
                    body = json.loads(raw)
                    if isinstance(body, dict) and "detail" in body:
                        d = body["detail"]
                        detail = d if isinstance(d, str) else json.dumps(d)
                except json.JSONDecodeError:
                    body = raw
                    detail = raw

            raise APIError(status_code=int(getattr(e, "code", 0) or 0), detail=detail, body=body) from None
        except urllib.error.URLError as e:
            raise APIError(status_code=0, detail=f"Could not reach API at {self.base_url}", body=str(e)) from None

    def get(self, path: str, *, params: Mapping[str, Any] | None = None, token: str | None = None) -> Any:
        return self.request("GET", path, params=params, token=token)

    def post(self, path: str, *, json_body: Any | None = None, token: str | None = None) -> Any:
        return self.request("POST", path, json_body=json_body, token=token)

    def patch(self, path: str, *, json_body: Any | None = None, token: str | None = None) -> Any:
        return self.request("PATCH", path, json_body=json_body, token=token)

