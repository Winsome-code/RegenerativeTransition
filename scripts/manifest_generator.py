"""Reads and writes data/gallery.json, ZIP parts and the caption CSV."""
import csv
import hashlib
import json
import os
import zipfile

PART_LIMIT = 1_800_000_000  # safely under GitHub's 2 GiB per file
CSV_FIELDS = ["id", "filename", "category", "caption", "keywords", "credit", "featured", "remove"]


def load(repo_dir):
    return json.loads((repo_dir / "data" / "gallery.json").read_text(encoding="utf-8"))


def save(repo_dir, data):
    path = repo_dir / "data" / "gallery.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def build_zips(files, out_dir, category):
    """files: list of Paths. Names carry a content key so changed ZIPs get new URLs."""
    parts, size = [[]], 0
    for f in sorted(files):
        if parts[-1] and size + f.stat().st_size > PART_LIMIT:
            parts.append([])
            size = 0
        parts[-1].append(f)
        size += f.stat().st_size
    out_dir.mkdir(parents=True, exist_ok=True)
    made = []
    for i, group in enumerate(p for p in parts if p):
        key = hashlib.sha256("|".join(f.name for f in group).encode()).hexdigest()[:8]
        target = out_dir / f"{category}-part{i + 1}-{key}.zip"
        if not target.exists():
            tmp = target.with_suffix(".tmp")
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:  # photos don't compress
                for f in group:
                    z.write(f, f.name)
            os.replace(tmp, target)
        made.append(target)
    return made


def export_csv(data, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, CSV_FIELDS)
        w.writeheader()
        for p in data["images"]:
            row = {k: p.get(k, "") for k in CSV_FIELDS}
            row["keywords"] = "; ".join(p.get("keywords", []))
            row["featured"] = "yes" if p.get("featured") else ""
            w.writerow(row)


def import_csv(data, path):
    """Applies text edits. Returns ids marked for removal."""
    by_id = {p["id"]: p for p in data["images"]}
    remove = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            p = by_id.get(row["id"])
            if not p:
                continue
            p["caption"], p["credit"] = row["caption"].strip(), row["credit"].strip()
            p["keywords"] = [k.strip() for k in row["keywords"].split(";") if k.strip()]
            p["featured"] = row["featured"].strip().lower() == "yes"
            if row["remove"].strip().lower() == "yes":
                remove.append(p["id"])
    return remove
