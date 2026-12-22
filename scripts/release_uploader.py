"""Uploads originals and ZIPs as GitHub Release assets."""
import time
from urllib.parse import quote

import requests

API = "https://api.github.com"


class ReleaseUploader:
    def __init__(self, repo, token):
        self.repo = repo
        self.http = requests.Session()
        self.http.headers.update({"Authorization": f"Bearer {token}",
                                  "Accept": "application/vnd.github+json"})
        self._releases = {}

    def url(self, tag, name):
        return f"https://github.com/{self.repo}/releases/download/{tag}/{quote(name)}"

    def _release(self, tag):
        if tag not in self._releases:
            r = self.http.get(f"{API}/repos/{self.repo}/releases/tags/{tag}", timeout=60)
            if r.status_code == 404:
                r = self.http.post(f"{API}/repos/{self.repo}/releases", timeout=60,
                                   json={"tag_name": tag, "name": tag})
            r.raise_for_status()
            self._releases[tag] = r.json()
        return self._releases[tag]

    def assets(self, tag):
        release, found, page = self._release(tag), {}, 1
        while True:
            r = self.http.get(f"{API}/repos/{self.repo}/releases/{release['id']}/assets",
                              params={"per_page": 100, "page": page}, timeout=60)
            r.raise_for_status()
            found.update({a["name"]: a for a in r.json()})
            if len(r.json()) < 100:
                return found
            page += 1

    def delete(self, tag, name):
        asset = self.assets(tag).get(name)
        if asset:
            self.http.delete(f"{API}/repos/{self.repo}/releases/assets/{asset['id']}",
                             timeout=60).raise_for_status()

    def upload(self, tag, path, retries=3):
        for attempt in range(1, retries + 1):
            try:
                old = self.assets(tag).get(path.name)
                if old and old["state"] == "uploaded" and old["size"] == path.stat().st_size:
                    return self.url(tag, path.name)
                if old:  # left over from an interrupted upload
                    self.delete(tag, path.name)
                target = self._release(tag)["upload_url"].split("{")[0]
                with open(path, "rb") as f:  # streamed from disk
                    r = self.http.post(target, params={"name": path.name}, data=f, timeout=1800,
                                       headers={"Content-Type": "application/octet-stream"})
                r.raise_for_status()
                return self.url(tag, path.name)
            except requests.RequestException:
                if attempt == retries:
                    raise
                time.sleep(5 * attempt)
