import os
from urllib.parse import urlsplit

from httpx import AsyncClient, Response

BASE_URL = os.getenv("PETRODB_API", default="")

_url = urlsplit(BASE_URL)
if _url.scheme not in ("http", "https") or not _url.hostname:
    if BASE_URL:
        raise ValueError(
            f"{BASE_URL} is not valid url. Check your PETRODB_API environment variable."
        )
    else:
        raise ValueError(
            "PETRODB_API environment variable must be set to your PetroDB instance url."
        )


class APIError(Exception):
    pass


def _check(r: Response) -> None:
    """Raise APIError for any non-2xx response, redirects included."""
    if r.is_success:
        return
    if r.is_redirect:
        raise APIError(
            f"{r.status_code} redirect to {r.headers.get('location')}. "
            "Check your PETRODB_API environment variable."
        )
    try:
        detail = r.json()["detail"]
    except ValueError, KeyError, TypeError:
        raise APIError(f"{r.status_code} {r.reason_phrase}") from None
    if isinstance(detail, list):
        detail = "; ".join(f"{d['loc'][-1]}: {d['msg']}" for d in detail)
    raise APIError(detail)


class APIClient:
    def __init__(self) -> None:
        self._client = AsyncClient(base_url=BASE_URL)
        self._token: str | None = None
        # kept in memory only, to log in again when the token expires
        self._credentials: tuple[str, str] | None = None

    @property
    def _headers(self) -> dict[str, str]:
        if self._token:
            return {"Authorization": f"Bearer {self._token}"}
        return {}

    async def login(self, username: str, password: str) -> str:
        r = await self._client.post(
            "/token",
            data={"grant_type": "password", "username": username, "password": password},
        )
        _check(r)
        data = r.json()
        self._token = data["access_token"]
        self._credentials = (username, password)
        return self._token

    async def _request(self, method: str, url: str, **kwargs) -> Response:
        r = await self._client.request(method, url, headers=self._headers, **kwargs)
        if r.status_code == 401 and self._credentials:
            await self.login(*self._credentials)
            r = await self._client.request(method, url, headers=self._headers, **kwargs)
        _check(r)
        return r

    # ── Projects ──────────────────────────────────────────────────

    async def get_projects(self) -> list[dict]:
        r = await self._request("GET", "/api/projects/")
        return r.json()

    async def get_project(self, project_id: int) -> dict:
        r = await self._request("GET", f"/api/project/{project_id}")
        return r.json()

    # ── Samples ───────────────────────────────────────────────────

    async def get_samples(self, project_id: int) -> list[dict]:
        r = await self._request("GET", f"/api/samples/{project_id}")
        return r.json()

    async def get_sample(self, project_id: int, sample_id: int) -> dict:
        r = await self._request("GET", f"/api/sample/{project_id}/{sample_id}")
        return r.json()

    async def create_sample(
        self, project_id: int, name: str, description: str | None = None
    ) -> dict:
        payload = {"name": name, "description": description or ""}
        r = await self._request("POST", f"/api/sample/{project_id}", json=payload)
        return r.json()

    async def update_sample(
        self,
        project_id: int,
        sample_id: int,
        name: str,
        description: str | None = None,
    ) -> dict:
        payload = {"name": name, "description": description or ""}
        r = await self._request(
            "PUT", f"/api/sample/{project_id}/{sample_id}", json=payload
        )
        return r.json()

    async def delete_sample(self, project_id: int, sample_id: int) -> None:
        await self._request("DELETE", f"/api/sample/{project_id}/{sample_id}")

    # ── Spots ─────────────────────────────────────────────────────

    async def get_spots(self, project_id: int, sample_id: int) -> list[dict]:
        r = await self._request("GET", f"/api/spots/{project_id}/{sample_id}")
        return r.json()

    async def get_spot(self, project_id: int, sample_id: int, spot_id: int) -> dict:
        r = await self._request("GET", f"/api/spot/{project_id}/{sample_id}/{spot_id}")
        return r.json()

    async def create_spot(
        self,
        project_id: int,
        sample_id: int,
        label: str,
        mineral: str | None = None,
        values: dict | None = None,
    ) -> dict:
        payload: dict = {"label": label, "values": values or {}}
        if mineral is not None:
            payload["mineral"] = mineral
        r = await self._request(
            "POST", f"/api/spot/{project_id}/{sample_id}", json=payload
        )
        return r.json()

    async def update_spot(
        self,
        project_id: int,
        sample_id: int,
        spot_id: int,
        label: str,
        mineral: str | None = None,
        values: dict | None = None,
    ) -> dict:
        payload: dict = {"label": label, "values": values or {}}
        if mineral is not None:
            payload["mineral"] = mineral
        r = await self._request(
            "PUT", f"/api/spot/{project_id}/{sample_id}/{spot_id}", json=payload
        )
        return r.json()

    async def delete_spot(self, project_id: int, sample_id: int, spot_id: int) -> None:
        await self._request("DELETE", f"/api/spot/{project_id}/{sample_id}/{spot_id}")

    # ── Areas ─────────────────────────────────────────────────────

    async def get_areas(self, project_id: int, sample_id: int) -> list[dict]:
        r = await self._request("GET", f"/api/areas/{project_id}/{sample_id}")
        return r.json()

    async def get_area(self, project_id: int, sample_id: int, area_id: int) -> dict:
        r = await self._request("GET", f"/api/area/{project_id}/{sample_id}/{area_id}")
        return r.json()

    async def create_area(
        self,
        project_id: int,
        sample_id: int,
        label: str,
        values: dict | None = None,
    ) -> dict:
        payload: dict = {"label": label, "values": values or {}}
        r = await self._request(
            "POST", f"/api/area/{project_id}/{sample_id}", json=payload
        )
        return r.json()

    async def update_area(
        self,
        project_id: int,
        sample_id: int,
        area_id: int,
        label: str,
        values: dict | None = None,
    ) -> dict:
        payload: dict = {"label": label, "values": values or {}}
        r = await self._request(
            "PUT", f"/api/area/{project_id}/{sample_id}/{area_id}", json=payload
        )
        return r.json()

    async def delete_area(self, project_id: int, sample_id: int, area_id: int) -> None:
        await self._request("DELETE", f"/api/area/{project_id}/{sample_id}/{area_id}")

    # ── Profiles ──────────────────────────────────────────────────

    async def get_profiles(self, project_id: int, sample_id: int) -> list[dict]:
        r = await self._request("GET", f"/api/profiles/{project_id}/{sample_id}")
        return r.json()

    async def get_profile(
        self, project_id: int, sample_id: int, profile_id: int
    ) -> dict:
        r = await self._request(
            "GET", f"/api/profile/{project_id}/{sample_id}/{profile_id}"
        )
        return r.json()

    async def create_profile(
        self,
        project_id: int,
        sample_id: int,
        label: str,
        mineral: str | None = None,
    ) -> dict:
        payload = {"label": label, "mineral": mineral or ""}
        r = await self._request(
            "POST", f"/api/profile/{project_id}/{sample_id}", json=payload
        )
        return r.json()

    async def update_profile(
        self,
        project_id: int,
        sample_id: int,
        profile_id: int,
        label: str,
        mineral: str | None = None,
    ) -> dict:
        payload = {"label": label, "mineral": mineral or ""}
        r = await self._request(
            "PUT", f"/api/profile/{project_id}/{sample_id}/{profile_id}", json=payload
        )
        return r.json()

    async def delete_profile(
        self, project_id: int, sample_id: int, profile_id: int
    ) -> None:
        await self._request(
            "DELETE", f"/api/profile/{project_id}/{sample_id}/{profile_id}"
        )

    # ── Profile Spots ─────────────────────────────────────────────

    async def get_profile_spots(
        self, project_id: int, sample_id: int, profile_id: int
    ) -> list[dict]:
        r = await self._request(
            "GET", f"/api/profilespots/{project_id}/{sample_id}/{profile_id}"
        )
        return r.json()

    async def get_profile_spot(
        self, project_id: int, sample_id: int, profile_id: int, spot_id: int
    ) -> dict:
        r = await self._request(
            "GET", f"/api/profilespot/{project_id}/{sample_id}/{profile_id}/{spot_id}"
        )
        return r.json()

    async def create_profile_spot(
        self,
        project_id: int,
        sample_id: int,
        profile_id: int,
        index: int,
        values: dict | None = None,
    ) -> dict:
        payload: dict = {"index": index, "values": values or {}}
        r = await self._request(
            "POST",
            f"/api/profilespot/{project_id}/{sample_id}/{profile_id}",
            json=payload,
        )
        return r.json()

    async def update_profile_spot(
        self,
        project_id: int,
        sample_id: int,
        profile_id: int,
        spot_id: int,
        index: int,
        values: dict | None = None,
    ) -> dict:
        payload: dict = {"index": index, "values": values or {}}
        r = await self._request(
            "PUT",
            f"/api/profilespot/{project_id}/{sample_id}/{profile_id}/{spot_id}",
            json=payload,
        )
        return r.json()

    async def delete_profile_spot(
        self, project_id: int, sample_id: int, profile_id: int, spot_id: int
    ) -> None:
        await self._request(
            "DELETE",
            f"/api/profilespot/{project_id}/{sample_id}/{profile_id}/{spot_id}",
        )
