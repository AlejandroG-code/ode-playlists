"""OAuth 2.0 PKCE authentication and persistent token store for Spotify."""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

from ..config import config_dir
from .models import SpotifyAuthError, SpotifyToken

SPOTIFY_AUTH_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"

DEFAULT_SCOPES: tuple[str, ...] = (
    "user-read-private",
    "playlist-read-private",
    "playlist-read-collaborative",
    "playlist-modify-public",
    "playlist-modify-private",
    "ugc-image-upload",
    "user-read-playback-state",
    "user-modify-playback-state",
)

_CALLBACK_OK_HTML = (
    "<!doctype html><html><body style='background:#121212;color:#eaeaea;"
    "font-family:sans-serif;text-align:center;padding:48px;'>"
    "<h2>Spotify conectado a Ode</h2>"
    "<p>Ya puedes cerrar esta pestana y volver a Ode.</p>"
    "</body></html>"
)

_CALLBACK_ERR_HTML = (
    "<!doctype html><html><body style='background:#121212;color:#ff8a8a;"
    "font-family:sans-serif;text-align:center;padding:48px;'>"
    "<h2>No se pudo completar el inicio de sesion</h2>"
    "<p>Vuelve a Ode para ver el detalle del error.</p>"
    "</body></html>"
)


def generate_pkce_pair() -> tuple[str, str]:
    """Return a (code_verifier, code_challenge) pair using S256."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(64)).rstrip(b"=").decode("ascii")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _sanitize_profile(name: str) -> str:
    clean = "".join(ch for ch in name.strip().lower() if ch.isalnum() or ch in ("-", "_"))
    return clean or "default"


def session_path_for_profile(profile: str = "default", base_dir: Path | None = None) -> Path:
    root = base_dir or config_dir()
    prof = _sanitize_profile(profile)
    if prof == "default":
        return root / "spotify_session.json"
    return root / f"spotify_session_{prof}.json"


def list_profiles(base_dir: Path | None = None) -> list[str]:
    """Return available Spotify profile names discovered in config_dir."""
    root = base_dir or config_dir()
    profiles = ["default"]
    if root.exists():
        for p in sorted(root.glob("spotify_session_*.json")):
            name = p.stem.removeprefix("spotify_session_")
            if name and name not in profiles:
                profiles.append(name)
    return profiles


class SpotifyAuth:
    """Handles Spotify OAuth 2.0 PKCE login, local token storage, and refresh."""

    def __init__(
        self,
        client_id: str,
        redirect_uri: str = "http://127.0.0.1:8888/callback",
        session_path: Path | None = None,
        profile: str = "default",
        scopes: tuple[str, ...] = DEFAULT_SCOPES,
    ) -> None:
        self.client_id = client_id.strip()
        self.redirect_uri = redirect_uri.strip()
        self.profile = _sanitize_profile(profile)
        self.scopes = scopes
        self._session_path = session_path or session_path_for_profile(self.profile)
        self._lock = threading.RLock()
        self._token: SpotifyToken | None = self._load_token()

    @property
    def is_authenticated(self) -> bool:
        with self._lock:
            return self._token is not None and bool(
                self._token.access_token or self._token.refresh_token
            )

    def _load_token(self) -> SpotifyToken | None:
        try:
            if not self._session_path.exists():
                return None
            raw = json.loads(self._session_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw.get("access_token"):
                return SpotifyToken.from_dict(raw)
        except Exception:
            return None
        return None

    def _save_token(self, token: SpotifyToken) -> None:
        self._session_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._session_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(token.to_dict(), indent=2), encoding="utf-8")
        if os.name == "posix":
            os.chmod(tmp, 0o600)
        tmp.replace(self._session_path)
        self._token = token

    def logout(self) -> None:
        """Clear in-memory and on-disk Spotify session."""
        with self._lock:
            self._token = None
            try:
                if self._session_path.exists():
                    self._session_path.unlink()
            except OSError:
                pass

    def build_authorize_url(self, state: str, code_challenge: str) -> str:
        if not self.client_id:
            raise SpotifyAuthError(
                "Falta configurar el Spotify Client ID (ODE_SPOTIFY_CLIENT_ID o Settings)."
            )
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(self.scopes),
            "state": state,
            "code_challenge_method": "S256",
            "code_challenge": code_challenge,
        }
        return f"{SPOTIFY_AUTH_URL}?{urllib.parse.urlencode(params)}"

    def login(self, timeout_seconds: float = 180.0, open_browser: bool = True) -> SpotifyToken:
        """Run interactive OAuth 2.0 PKCE flow using a local loopback callback server."""
        if not self.client_id:
            raise SpotifyAuthError(
                "Falta configurar el Spotify Client ID (ODE_SPOTIFY_CLIENT_ID o Settings)."
            )

        parsed = urllib.parse.urlparse(self.redirect_uri)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 8888
        expected_path = parsed.path or "/callback"

        state = secrets.token_urlsafe(24)
        verifier, challenge = generate_pkce_pair()
        auth_url = self.build_authorize_url(state=state, code_challenge=challenge)

        result: dict[str, str | None] = {"code": None, "error": None, "state": None}
        done_event = threading.Event()

        class _CallbackHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                req_url = urllib.parse.urlparse(self.path)
                if req_url.path != expected_path:
                    self.send_response(404)
                    self.end_headers()
                    return
                query = urllib.parse.parse_qs(req_url.query)
                result["code"] = (query.get("code") or [None])[0]
                result["error"] = (query.get("error") or [None])[0]
                result["state"] = (query.get("state") or [None])[0]

                ok = bool(result["code"]) and not result["error"]
                body = (_CALLBACK_OK_HTML if ok else _CALLBACK_ERR_HTML).encode("utf-8")
                self.send_response(200 if ok else 400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                done_event.set()

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

        try:
            server = http.server.HTTPServer((host, port), _CallbackHandler)
        except OSError as exc:
            raise SpotifyAuthError(
                f"No se pudo abrir el servidor local en {host}:{port}: {exc}"
            ) from exc

        server.timeout = 0.5
        server_thread = threading.Thread(
            target=self._serve_until_done,
            args=(server, done_event, timeout_seconds),
            daemon=True,
        )
        server_thread.start()

        try:
            if open_browser:
                webbrowser.open(auth_url)
            if not done_event.wait(timeout=timeout_seconds):
                raise SpotifyAuthError("Tiempo de espera agotado esperando la autorizacion de Spotify.")
        finally:
            server.server_close()

        if result["error"]:
            raise SpotifyAuthError(f"Spotify rechazo la autorizacion: {result['error']}")
        if result["state"] != state:
            raise SpotifyAuthError("Estado OAuth invalido (posible mismatch de sesion).")
        if not result["code"]:
            raise SpotifyAuthError("Spotify no devolvio codigo de autorizacion.")

        return self._exchange_code(result["code"], verifier)

    @staticmethod
    def _serve_until_done(
        server: http.server.HTTPServer,
        done_event: threading.Event,
        timeout_seconds: float,
    ) -> None:
        deadline = time.monotonic() + timeout_seconds
        while not done_event.is_set() and time.monotonic() < deadline:
            server.handle_request()

    def _exchange_code(self, code: str, code_verifier: str) -> SpotifyToken:
        payload = {
            "client_id": self.client_id,
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "code_verifier": code_verifier,
        }
        data = self._post_token(payload)
        token = SpotifyToken(
            access_token=str(data["access_token"]),
            refresh_token=str(data.get("refresh_token", "")),
            expires_at=time.time() + float(data.get("expires_in", 3600)),
            scope=str(data.get("scope", "")),
            token_type=str(data.get("token_type", "Bearer")),
        )
        with self._lock:
            self._save_token(token)
        return token

    def refresh_access_token(self) -> SpotifyToken:
        """Refresh the access token using the stored refresh_token."""
        with self._lock:
            if not self._token or not self._token.refresh_token:
                raise SpotifyAuthError("No hay refresh token disponible. Inicia sesion nuevamente.")
            refresh_token = self._token.refresh_token

        payload = {
            "client_id": self.client_id,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        }
        data = self._post_token(payload)
        token = SpotifyToken(
            access_token=str(data["access_token"]),
            refresh_token=str(data.get("refresh_token") or refresh_token),
            expires_at=time.time() + float(data.get("expires_in", 3600)),
            scope=str(data.get("scope", "")),
            token_type=str(data.get("token_type", "Bearer")),
        )
        with self._lock:
            self._save_token(token)
        return token

    def get_valid_access_token(self, force_refresh: bool = False) -> str:
        """Return a valid access token, refreshing automatically if expired."""
        with self._lock:
            if not self._token:
                raise SpotifyAuthError("No has iniciado sesion en Spotify.")
            if not force_refresh and not self._token.is_expired():
                return self._token.access_token
        refreshed = self.refresh_access_token()
        return refreshed.access_token

    @staticmethod
    def _post_token(payload: dict[str, str]) -> dict[str, Any]:
        encoded = urllib.parse.urlencode(payload).encode("utf-8")
        req = urllib.request.Request(
            SPOTIFY_TOKEN_URL,
            data=encoded,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise SpotifyAuthError(f"Error de autenticacion Spotify ({exc.code}): {body}") from exc
        except urllib.error.URLError as exc:
            raise SpotifyAuthError(f"Error de red al contactar Spotify: {exc.reason}") from exc
