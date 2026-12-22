// Download links point at pre-built files; nothing is zipped in the browser.
function renderZipLinks(box, data, categoryId) {
  box.replaceChildren();
  if (categoryId === 'all') {
    box.textContent = 'Choose a category to download all its originals as a ZIP.';
    return;
  }
  const parts = (data.zips || {})[categoryId] || [];
  if (!parts.length) {
    box.textContent = 'ZIP download is not available for this category yet.';
    return;
  }
  parts.forEach((part, i) => {
    const a = document.createElement('a');
    a.className = 'button';
    a.href = part.url;
    const label = parts.length > 1 ? ` part ${i + 1} of ${parts.length}` : '';
    a.textContent = `Download ZIP${label} (${(part.size / 1048576).toFixed(0)} MB)`;
    box.append(a);
  });
  box.append('Full-resolution originals, not previews.');
}
