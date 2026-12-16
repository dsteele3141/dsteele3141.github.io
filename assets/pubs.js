// Topic chips, search and preprint toggle for the publication list.
// The list is plain HTML, so it still shows in full without this script.
(() => {
  const chips = [...document.querySelectorAll('.chip')];
  const q = document.getElementById('q'), xk = document.getElementById('xk'), n = document.getElementById('n');
  const items = [...document.querySelectorAll('#publist li')];
  let topic = new URLSearchParams(location.search).get('topic') || 'all';

  function apply() {
    const words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const li of items) {
      const ok = (topic === 'all' || li.dataset.t.split(' ').includes(topic))
        && (xk.checked || li.dataset.k === 'article')
        && words.every(w => li.textContent.toLowerCase().includes(w));
      li.classList.toggle('hide', !ok);
      if (ok) shown++;
    }
    for (const ol of document.querySelectorAll('#publist ol.pubs')) {
      const empty = !ol.querySelector('li:not(.hide)');
      ol.classList.toggle('hide', empty);
      ol.previousElementSibling.classList.toggle('hide', empty);
    }
    chips.forEach(c => c.classList.toggle('on', c.dataset.t === topic));
    n.textContent = shown + ' of ' + items.length + ' shown';
    const u = new URL(location);
    topic === 'all' ? u.searchParams.delete('topic') : u.searchParams.set('topic', topic);
    history.replaceState(null, '', u);
  }
  chips.forEach(c => c.addEventListener('click', () => { topic = c.dataset.t; apply(); }));
  q.addEventListener('input', apply);
  xk.addEventListener('change', apply);
  apply();
})();
