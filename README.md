# Regenerative Transition photo gallery

No installs? Follow WEB-GUIDE.md instead of the Windows steps below.

Site: GitHub Pages. Originals and ZIPs: GitHub Releases. Backup: keep your camera
originals in Google Drive (upload by hand or with Drive for desktop).

## One-time setup (Windows)
1. Install Python 3.10+ (tick "Add to PATH") and GitHub Desktop.
2. Create a **public** GitHub repository, clone it with GitHub Desktop, copy these files
   into it, commit and push.
3. Repository Settings > Pages > Deploy from a branch > `main` / `(root)`.
4. Create a token: GitHub Settings > Developer settings > Fine-grained tokens.
   Access: only this repository. Permission: **Contents: Read and write**.
   Never save the token in the repository.
5. Optional: set `contactEmail` in `data/gallery.json` to show "Report a broken link".

## Custom subdomain
1. Pages settings > Custom domain > enter e.g. `photos.yourdomain.org` > Save.
2. At your DNS provider add: `CNAME  photos  <github-username-or-org>.github.io`
3. When the DNS check passes, tick **Enforce HTTPS** (can take up to a day).

## Publishing photos
1. Double-click `run_tool.bat`.
2. Enter `owner/repo` and the token. Add photos, choose a category, press **Upload**.
3. Commit and push in GitHub Desktop. The site updates in a few minutes.
4. Test in a private/incognito window: view, single download, ZIP. Press **Verify links**.

- **Captions / featured / takedown:** Export CSV, edit (`featured` or `remove` = `yes`;
  keywords separated by `;`), Import CSV, push. Do not edit the `id` column.
- **Work folder:** holds the public copies used for ZIPs. Do not delete it, and use
  the same computer (or move the folder with you).

## Future events
New repository, copy these files, reset `images` to `[]` and `zips` to `{}` in
`data/gallery.json`, edit the event text and categories, delete old previews and thumbs,
and use a new work folder. If the title changes, also edit `<title>` and `<h1>` in `index.html`.

## Limits and cautions
- Pages: 1 GB site, 100 GB/month bandwidth (soft). Releases: under 2 GiB per file,
  1000 files per release (one release per category, so about 990 photos each).
- Releases are meant for software distribution; heavy photo traffic is a grey area.
  Keep your Drive backup.
- Publish only with consent. GPS is removed from public copies; other camera data stays.
- A removed photo's preview remains in Git history. For a strict takedown, the history
  must be purged too.
