// Display-only operations: escaped server data and the CSV remain unchanged.
(() => {
  const panel = document.getElementById(__TABLE_ID__);
  if (!panel || panel.dataset.bound) return;
  panel.dataset.bound = 'true';
  const body = panel.querySelector('tbody');
  const input = panel.querySelector('input');
  const output = panel.querySelector('output');
  const filter = () => {
    const needle = input.value.toLocaleLowerCase();
    const rows = [...body.rows];
    for (const row of rows) row.hidden = !row.textContent.toLocaleLowerCase().includes(needle);
    output.textContent = `${rows.filter(r => !r.hidden).length} / ${rows.length}`;
  };
  input.addEventListener('input', filter);
  panel.querySelectorAll('th button').forEach((button, column) => {
    button.addEventListener('click', () => {
      const header = button.parentElement;
      const asc = header.getAttribute('aria-sort') !== 'ascending';
      panel.querySelectorAll('th').forEach(h => h.setAttribute('aria-sort', 'none'));
      header.setAttribute('aria-sort', asc ? 'ascending' : 'descending');
      const rows = [...body.rows];
      rows.sort((a, b) => {
        const x = a.cells[column].textContent, y = b.cells[column].textContent;
        const order = x.trim() && y.trim() && Number.isFinite(Number(x)) && Number.isFinite(Number(y))
          ? Number(x)-Number(y) : x.localeCompare(y, undefined, {numeric:true});
        return asc ? order : -order;
      });
      rows.forEach(row => body.append(row));
    });
  });
  const fullscreen = panel.querySelector('[data-c2-fullscreen]');
  const originalLabel = fullscreen.textContent;
  panel.addEventListener('fullscreenchange', () => {
    const active = document.fullscreenElement === panel;
    fullscreen.textContent = active ? fullscreen.dataset.exit : originalLabel;
    fullscreen.setAttribute('aria-pressed', String(active));
  });
  fullscreen.addEventListener('click', () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else panel.requestFullscreen();
  });
  filter();
})();
