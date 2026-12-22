(async () => {
  const $ = id => document.getElementById(id);
  let data;
  try {
    const res = await fetch('data/gallery.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error(res.status);
    data = await res.json();
  } catch {
    $('status').textContent = 'The gallery could not be loaded. Please refresh or try again later.';
    return;
  }
  const { event, categories, images } = data;
  for (const k of ['organiser', 'title', 'subtitle', 'intro']) $(k).textContent = event[k] || '';
  const names = Object.fromEntries(categories.map(c => [c.id, c.name]));
  let active = 'all';

  function render() {
    const words = $('search').value.toLowerCase().split(/\s+/).filter(Boolean);
    const shown = images.filter(p => {
      const text = [p.caption, p.filename, p.credit, names[p.category], ...(p.keywords || [])].join(' ').toLowerCase();
      return (active === 'all' || p.category === active) && words.every(w => text.includes(w));
    }).sort((a, b) => Number(b.featured) - Number(a.featured));

    $('grid').replaceChildren(...shown.map((p, i) => {
      const card = document.createElement('button');
      card.className = 'card';
      const img = new Image();
      img.loading = 'lazy';
      img.width = p.width;
      img.height = p.height;
      img.alt = p.caption || p.filename;
      img.onerror = () => { card.classList.add('broken'); card.textContent = 'Image unavailable'; };
      img.src = p.thumb;
      card.append(img);
      card.onclick = () => Lightbox.open(shown, i, { names, email: event.contactEmail });
      return card;
    }));
    $('status').textContent = !images.length ? 'Photographs will appear here soon.'
      : shown.length ? '' : 'No photographs match your search.';
    renderZipLinks($('downloads'), data, active);
  }

  const all = [{ id: 'all', name: 'All' }, ...categories];
  $('filters').replaceChildren(...all.map(c => {
    const b = document.createElement('button');
    const count = c.id === 'all' ? images.length : images.filter(p => p.category === c.id).length;
    b.textContent = `${c.name} (${count})`;
    b.setAttribute('aria-pressed', c.id === active);
    b.onclick = () => {
      active = c.id;
      [...$('filters').children].forEach(x => x.setAttribute('aria-pressed', x === b));
      render();
    };
    return b;
  }));
  $('search').oninput = render;
  render();
})();
