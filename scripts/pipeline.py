"""Processing steps, independent of the window so they can be tested."""
import re
from pathlib import Path

import image_tools
import manifest_generator as manifest


class Pipeline:
    def __init__(self, repo_dir, work_dir, uploader, log=print):
        self.repo, self.work = Path(repo_dir), Path(work_dir)
        self.up, self.log = uploader, log

    def _tag(self, category):
        return f"photos-{category}"

    def _public_path(self, p):
        return self.work / "public" / p["category"] / p["asset"]

    def process(self, files, category, caption="", keywords=(), credit="", progress=lambda *_: None):
        """Returns the list of files that failed."""
        data = manifest.load(self.repo)
        known = {p["id"] for p in data["images"]}
        failed, added = [], 0
        for n, src in enumerate(map(Path, files), 1):
            try:
                digest = image_tools.sha256(src)
                pid = digest[:16]
                if pid in known:
                    self.log(f"Duplicate, skipped: {src.name}")
                    continue
                stem = re.sub(r"[^A-Za-z0-9_-]+", "-", src.stem).strip("-")[:60] or "photo"
                asset = f"{stem}-{pid[:8]}{src.suffix.lower()}"
                preview = f"previews/{category}/{pid}.webp"
                thumb = f"thumbs/{category}/{pid}.webp"
                width, height = image_tools.make_previews(src, self.repo / preview, self.repo / thumb)
                public = self.work / "public" / category / asset
                image_tools.public_copy(src, public)
                url = self.up.upload(self._tag(category), public)
                data["images"].append({
                    "id": pid, "filename": src.name, "asset": asset, "category": category,
                    "preview": preview, "thumb": thumb, "original": url,
                    "width": width, "height": height, "caption": caption,
                    "keywords": list(keywords), "credit": credit, "featured": False})
                known.add(pid)
                added += 1
                manifest.save(self.repo, data)  # saved per photo, so a crash loses nothing
                self.log(f"Uploaded: {src.name}")
            except Exception as e:
                failed.append(str(src))
                self.log(f"FAILED: {src.name}: {e}")
            finally:
                progress(n, len(files))
        stale_zip = any(p["category"] == category for p in data["images"]) and \
            category not in data["zips"]
        if added or stale_zip:
            try:
                self.rebuild_zip(category)
            except Exception as e:
                self.log(f"ZIP FAILED for {category}: {e}. Use 'Rebuild ZIPs'.")
        return failed

    def rebuild_zip(self, category, purge=False):
        data = manifest.load(self.repo)
        files = [self._public_path(p) for p in data["images"] if p["category"] == category]
        missing = [f.name for f in files if not f.exists()]
        if missing:
            raise RuntimeError(f"{len(missing)} local copies missing from the work folder")
        tag = self._tag(category)
        zips = manifest.build_zips(files, self.work / "zips", category)
        entries = [{"url": self.up.upload(tag, z), "size": z.stat().st_size} for z in zips]
        # Keep the previous ZIP online until the next run (the live site may still link to it).
        keep = {z.name for z in zips}
        if not purge:
            keep |= {e["url"].rsplit("/", 1)[1] for e in data["zips"].get(category, [])}
        data["zips"][category] = entries
        manifest.save(self.repo, data)
        for name in self.up.assets(tag):
            if name.endswith(".zip") and name not in keep:
                self.up.delete(tag, name)
        self.log(f"ZIP ready: {category}")

    def apply_csv(self, path):
        data = manifest.load(self.repo)
        remove = set(manifest.import_csv(data, path))
        gone = [p for p in data["images"] if p["id"] in remove]
        for p in gone:
            self.up.delete(self._tag(p["category"]), p["asset"])
            for f in (self.repo / p["preview"], self.repo / p["thumb"], self._public_path(p)):
                f.unlink(missing_ok=True)
            data["images"].remove(p)
            manifest.save(self.repo, data)
            self.log(f"Removed: {p['filename']}")
        manifest.save(self.repo, data)
        for category in {p["category"] for p in gone}:
            self.rebuild_zip(category, purge=True)
        self.log("CSV changes applied.")
