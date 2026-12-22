"""Runs inside GitHub Actions. Reads photos from draft releases named inbox-<category-id>."""
import csv
import os
import tempfile
from pathlib import Path

import manifest_generator as manifest
from image_tools import EXTENSIONS
from pipeline import Pipeline
from release_uploader import API, ReleaseUploader

REPO_DIR = Path(__file__).resolve().parent.parent


def download(up, asset, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with up.http.get(asset["url"], headers={"Accept": "application/octet-stream"},
                     stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for block in r.iter_content(1 << 20):
                f.write(block)


def drafts(up):
    """{category id: release} for unpublished inbox releases."""
    found, page, seen = {}, 1, []
    while True:
        r = up.http.get(f"{API}/repos/{up.repo}/releases",
                        params={"per_page": 100, "page": page}, timeout=60)
        r.raise_for_status()
        for release in r.json():
            if not release["draft"]:
                continue
            seen.append(release["name"] or release["tag_name"])
            for label in (release["name"], release["tag_name"]):
                label = (label or "").strip().lower()
                if label.startswith("inbox-"):
                    found.setdefault(label[6:], []).append(release)
                    break
        if len(r.json()) < 100:
            print(f"Draft releases seen: {seen or 'none'}")
            print(f"Inbox categories found: {list(found) or 'none'}")
            return found
        page += 1


def inbox_assets(up, release):
    found, page = [], 1
    while True:
        r = up.http.get(f"{API}/repos/{up.repo}/releases/{release['id']}/assets",
                        params={"per_page": 100, "page": page}, timeout=60)
        r.raise_for_status()
        found += r.json()
        if len(r.json()) < 100:
            return found
        page += 1


def restore(pipe, category):
    """The runner starts empty, so fetch published copies before rebuilding a ZIP.
    Entries whose file is missing from the release are dropped so the run can continue."""
    data = manifest.load(pipe.repo)
    images = [p for p in data["images"] if p["category"] == category]
    if not images:
        return
    assets = pipe.up.assets(f"photos-{category}")
    for p in images:
        if p["asset"] not in assets:
            print(f"::warning::{p['filename']} is missing from the release. Removed from the gallery; upload it again.")
            data["images"].remove(p)
            for f in (pipe.repo / p["preview"], pipe.repo / p["thumb"]):
                f.unlink(missing_ok=True)
            continue
        dest = pipe._public_path(p)
        if not dest.exists():
            download(pipe.up, assets[p["asset"]], dest)
    manifest.save(pipe.repo, data)


def run(pipe, temp, env):
    data = manifest.load(pipe.repo)
    valid = {c["id"] for c in data["categories"]}
    remove = {n.strip().lower() for n in env.get("REMOVE", "").split(",") if n.strip()}
    if remove:
        gone = [p for p in data["images"]
                if p["filename"].lower() in remove or p["id"] in remove]
        print(f"Removing {len(gone)} photo(s)")
        for category in {p["category"] for p in gone}:
            restore(pipe, category)
        sheet = temp / "remove.csv"
        manifest.export_csv(data, sheet)
        with open(sheet, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        ids = {p["id"] for p in gone}
        for row in rows:
            row["remove"] = "yes" if row["id"] in ids else ""
        with open(sheet, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, manifest.CSV_FIELDS)
            w.writeheader()
            w.writerows(rows)
        pipe.apply_csv(sheet)

    failures = 0
    for category, releases in drafts(pipe.up).items():
        if category not in valid:
            print(f"::warning::No category called '{category}'. Rename the draft release.")
            continue
        restore(pipe, category)
        for release in releases:
            files = {}
            listed = inbox_assets(pipe.up, release) or release.get("assets") or []
            print(f"{release.get('name') or release.get('tag_name')}: {len(listed)} file(s) attached: "
                  f"{[a['name'] + ' (' + a['state'] + ')' for a in listed][:20]}")
            for asset in listed:
                if Path(asset["name"]).suffix.lower() not in EXTENSIONS:
                    print(f"::warning::Skipped {asset['name']} (JPEG, PNG or WebP only)")
                    continue
                dest = temp / "inbox" / str(release["id"]) / asset["name"]
                download(pipe.up, asset, dest)
                files[str(dest)] = asset
            if not files:
                continue
            failed = pipe.process(
                list(files), category, caption=env.get("CAPTION", "").strip(),
                credit=env.get("CREDIT", "").strip(),
                keywords=[k.strip() for k in env.get("KEYWORDS", "").split(";") if k.strip()])
            failures += len(failed)
            for path, asset in files.items():
                if path not in failed:  # published: clear it from the inbox
                    pipe.up.http.delete(asset["url"], timeout=60).raise_for_status()
    if failures:
        print(f"::warning::{failures} photo(s) failed and stay in the inbox. Run again.")


if __name__ == "__main__":
    uploader = ReleaseUploader(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"])
    with tempfile.TemporaryDirectory() as folder:
        run(Pipeline(REPO_DIR, Path(folder) / "work", uploader), Path(folder), os.environ)
