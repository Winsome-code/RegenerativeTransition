# Publish from the browser (nothing to install)

## One-time setup
1. github.com > **New repository** > **Public** > tick **Add a README**.
2. Right-click the zip in Windows > **Extract All**.
3. In the repository: **Add file > Upload files**. Drag in everything *inside* the extracted
   folder (`index.html`, `assets`, `data`, `scripts`, ...) > **Commit changes**.
4. **Settings > Pages > Source: GitHub Actions**.
5. Check that `.github/workflows/publish.yml` is in the repository. If it is missing:
   **Add file > Create new file**, type that exact path as the name, paste the file's
   contents, commit.
6. **Actions** tab > **Publish photos** > **Run workflow**. The site link appears on the run.
7. Custom domain: **Settings > Pages > Custom domain**, plus a DNS record
   `CNAME  photos  <username-or-org>.github.io`. Then tick **Enforce HTTPS**.

## Publish photos
1. **Releases > Draft a new release**.
2. Title: `inbox-` + category: `inbox-event-highlights`, `inbox-speakers-delegates`,
   `inbox-farmers-communities` or `inbox-field-visits`.
3. Drag in JPEG/PNG photos (about 50 at a time), wait for uploads to finish,
   then **Save draft**. If asked for a tag, type the same text as the title. **Never click Publish release**: drafts keep GPS data private.
4. **Actions > Publish photos > Run workflow**. Add caption, keywords or credit if wanted.
5. After the green tick, check the site in a private window. Any warning is shown on the run.

## Changes
- **Remove:** Run workflow with the filenames in the *remove* box.
- **Captions / featured:** open `data/gallery.json`, click the pencil, edit, commit.
  The site redeploys by itself. Wait for any running publish to finish first.
- **Categories or event text:** edit `data/gallery.json` the same way.

GitHub may change some characters in filenames (for example spaces become dots).
