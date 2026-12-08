"""Minimal Notion REST client and the digest database."""

import time

import httpx

API = "https://api.notion.com/v1/"
VERSION = "2022-06-28"
DATABASE_TITLE = "Video digests"
SCHEMA = {
    "Name": {"title": {}},
    "Video ID": {"rich_text": {}},
    "URL": {"url": {}},
    "Speaker": {"rich_text": {}},
    "Channel": {"select": {}},
    "Published": {"date": {}},
    "Duration (min)": {"number": {}},
    "Topics": {"multi_select": {}},
    "Status": {"select": {"options": [{"name": "Queued"}, {"name": "Unread"}, {"name": "Read"}]}},
    "Model": {"select": {}},
}


def page_id_from(value: str) -> str:
    """Accept a page ID or a full Notion link."""
    tail = value.split("?")[0].rstrip("/").split("/")[-1].replace("-", "")
    return tail[-32:]


class NotionClient:
    def __init__(self, token: str, http: httpx.Client | None = None):
        self._http = http or httpx.Client(timeout=60, transport=httpx.HTTPTransport(retries=3))
        self._headers = {"Authorization": f"Bearer {token}", "Notion-Version": VERSION}

    def request(self, method: str, path: str, **kwargs) -> dict:
        for attempt in range(4):
            response = self._http.request(method, API + path, headers=self._headers, **kwargs)
            if response.status_code == 429 and attempt < 3:
                time.sleep(float(response.headers.get("Retry-After", 1)))
                continue
            if response.is_error:
                raise RuntimeError(f"Notion {response.status_code}: {response.json().get('message')}")
            return response.json()
        raise AssertionError("unreachable")

    def results(self, method: str, path: str, body: dict | None = None) -> list[dict]:
        """All pages of a list endpoint."""
        found, cursor = [], None
        while True:
            paging = {"start_cursor": cursor} if cursor else {}
            if method == "GET":
                data = self.request(method, path, params=paging)
            else:
                data = self.request(method, path, json={**(body or {}), **paging})
            found += data["results"]
            if not data.get("has_more"):
                return found
            cursor = data["next_cursor"]


class NotionDatabase:
    """The digest database inside the parent page."""

    def __init__(self, client: NotionClient, parent_page: str):
        self.client = client
        self._parent = page_id_from(parent_page)
        self._id: str | None = None

    def find_id(self) -> str | None:
        for block in self.client.results("GET", f"blocks/{self._parent}/children"):
            if block["type"] == "child_database" and block["child_database"]["title"] == DATABASE_TITLE:
                return block["id"]
        return None

    @property
    def id(self) -> str:
        self._id = self._id or self.find_id()
        if not self._id:
            raise SystemExit("The Notion database does not exist. Run: digest setup-notion")
        return self._id

    def create(self) -> str:
        """Create the database once. Safe to run again."""
        existing = self.find_id()
        if existing:
            return existing
        body = {
            "parent": {"type": "page_id", "page_id": self._parent},
            "title": [{"type": "text", "text": {"content": DATABASE_TITLE}}],
            "properties": SCHEMA,
        }
        return self.client.request("POST", "databases", json=body)["id"]

    def query(self, filter_: dict) -> list[dict]:
        return self.client.results("POST", f"databases/{self.id}/query", {"filter": filter_})

    def queued(self) -> list[dict]:
        return self.query({"property": "Status", "select": {"equals": "Queued"}})
