const Lightbox = (() => {
  const $ = id => document.getElementById(id);
  let list = [], index = 0, info = {}, startX = 0;

  function show(i) {
    index = (i + list.length) % list.length;
    const p = list[index];
    $('large').src = p.preview;
    $('large').alt = p.caption || p.filename;
    $('caption').textContent = p.caption || p.filename;
    $('meta').textContent = [info.names[p.category], p.credit && `Photo: ${p.credit}`].filter(Boolean).join(' · ');
    $('download').href = p.original;
    $('report').hidden = !info.email;
    $('report').href = `mailto:${info.email}?subject=${encodeURIComponent('Broken photo link: ' + p.filename)}`;
  }
  function open(photos, i, details) {
    list = photos; info = details;
    show(i);
    $('viewer').showModal(); // Escape closes it natively
  }
  $('close').onclick = () => $('viewer').close();
  $('prev').onclick = () => show(index - 1);
  $('next').onclick = () => show(index + 1);
  $('viewer').addEventListener('keydown', e => {
    if (e.key === 'ArrowLeft') show(index - 1);
    if (e.key === 'ArrowRight') show(index + 1);
  });
  $('viewer').addEventListener('touchstart', e => startX = e.touches[0].clientX, { passive: true });
  $('viewer').addEventListener('touchend', e => {
    const dx = e.changedTouches[0].clientX - startX;
    if (Math.abs(dx) > 60) show(index + (dx < 0 ? 1 : -1));
  });
  return { open };
})();
