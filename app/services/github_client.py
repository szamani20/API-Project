"""Thin synchronous wrapper around the GitHub REST API."""
import httpx


class GitHubClient:
    """Client for the subset of GitHub endpoints used by this service."""

    def __init__(
            self, base_url: str, api_key: str | None, per_page: int, max_pages: int
    ) -> None:
        """Configure an httpx client with auth headers and pagination caps."""
        self._per_page = per_page
        self._max_pages = max_pages

        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if api_key is not None:
            headers["Authorization"] = f"Bearer {api_key}"
        self._client = httpx.Client(
            base_url=base_url,
            headers=headers,
            timeout=30.0,
        )

    def close(self) -> None:
        """Close the underlying httpx client."""
        self._client.close()

    def get_repository(self, owner: str, repo: str) -> dict:
        """Return the raw repository metadata payload from GitHub."""
        response = self._client.get(f"/repos/{owner}/{repo}")
        response.raise_for_status()
        return response.json()

    def list_commits(self, owner: str, repo: str) -> list[dict]:
        """Return up to `max_pages * per_page` commits for the repo."""
        return self._paginate(f"/repos/{owner}/{repo}/commits")

    def list_pull_requests(self, owner: str, repo: str) -> list[dict]:
        """Return up to `max_pages * per_page` PRs (all states) for the repo."""
        return self._paginate(
            f"/repos/{owner}/{repo}/pulls", extra_params={"state": "all"}
        )

    def _paginate(
            self, path: str, extra_params: dict | None = None
    ) -> list[dict]:
        """Walk a paginated list endpoint until empty, short page, or the cap."""
        items: list[dict] = []
        base_params = {"per_page": self._per_page, **(extra_params or {})}
        for page in range(1, self._max_pages + 1):
            response = self._client.get(path, params={**base_params, "page": page})
            response.raise_for_status()
            batch = response.json()
            if not batch:
                break
            items.extend(batch)
            if len(batch) < self._per_page:
                break
        return items
