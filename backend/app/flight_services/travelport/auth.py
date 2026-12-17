#!/usr/bin/env python3
"""Travelport OAuth 2.0 authentication and token management."""

import os
import time
import uuid
import httpx
from dataclasses import dataclass
from dotenv import load_dotenv
from typing import Optional, Dict

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', 'api', '.env'))
load_dotenv()

@dataclass
class TravelportCredentials:
    username: str
    password: str
    client_id: str
    client_secret: str
    base_url: str = "https://api.pp.travelport.net/11"
    auth_url: str = "https://auth.pp.travelport.com/oauth/token"
    pcc: Optional[str] = None

@dataclass
class TokenResponse:
    access_token: str
    expires_in: int
    token_type: str
    scope: str
    issued_at: float

    @property
    def is_expired(self) -> bool:
        return time.time() >= (self.issued_at + self.expires_in - 60)

class TravelportAuth:
    def __init__(self, credentials: Optional[TravelportCredentials] = None):
        self.credentials = credentials or self._load_credentials_from_env()
        self._token: Optional[TokenResponse] = None

    def _load_credentials_from_env(self) -> TravelportCredentials:
        username = os.getenv("TRAVELPORT_USERNAME")
        password = os.getenv("TRAVELPORT_PASSWORD")
        client_id = os.getenv("TRAVELPORT_CLIENT_ID")
        client_secret = os.getenv("TRAVELPORT_CLIENT_SECRET")
        base_url = os.getenv("TRAVELPORT_BASE_URL") or os.getenv("TRAVELPORT_API_URL") or "https://api.pp.travelport.net/11"
        auth_url = os.getenv("TRAVELPORT_AUTH_URL") or "https://auth.pp.travelport.com/oauth/token"
        pcc = os.getenv("TRAVELPORT_PCC")

        missing = []
        if not username:
            missing.append("TRAVELPORT_USERNAME")
        if not password:
            missing.append("TRAVELPORT_PASSWORD")
        if not client_id:
            missing.append("TRAVELPORT_CLIENT_ID")
        if not client_secret:
            missing.append("TRAVELPORT_CLIENT_SECRET")

        if missing:
            raise ValueError(f"Missing required Travelport environment variables: {', '.join(missing)}")

        return TravelportCredentials(
            username=username,
            password=password,
            client_id=client_id,
            client_secret=client_secret,
            base_url=base_url,
            auth_url=auth_url,
            pcc=pcc
        )

    def invalidate_token(self) -> None:
        """Invalidate the cached token, forcing a refresh on next call."""
        self._token = None

    def get_access_token_sync(self, force_refresh: bool = False) -> str:
        """Get a valid access token, caching and refreshing as needed."""
        if not force_refresh and self._token and not self._token.is_expired:
            return self._token.access_token

        payload = {
            "grant_type": "password",
            "username": self.credentials.username,
            "password": self.credentials.password,
            "client_id": self.credentials.client_id,
            "client_secret": self.credentials.client_secret,
        }

        with httpx.Client() as client:
            # Try JSON format first per Travelport dashboard specification
            response = client.post(
                self.credentials.auth_url,
                json=payload,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                timeout=30
            )
            # If JSON content type fails with client error, fallback to form-urlencoded
            if response.status_code in [400, 415]:
                response = client.post(
                    self.credentials.auth_url,
                    data=payload,
                    headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
                    timeout=30
                )

            response.raise_for_status()
            token_data = response.json()

            self._token = TokenResponse(
                access_token=token_data["access_token"],
                expires_in=int(token_data.get("expires_in", 1800)),
                token_type=token_data.get("token_type", "Bearer"),
                scope=token_data.get("scope", ""),
                issued_at=time.time()
            )

            return self._token.access_token

    def get_auth_headers(self, force_refresh: bool = False) -> Dict[str, str]:
        """Generate authenticated API headers including PCC and TraceId."""
        token = self.get_access_token_sync(force_refresh=force_refresh)
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "TraceId": str(uuid.uuid4())
        }
        if self.credentials.pcc:
            headers["TVP-PCC-Core"] = self.credentials.pcc
        return headers
