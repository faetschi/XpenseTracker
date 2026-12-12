// Category donut interaction. Runs entirely in the browser so toggling costs the Pi nothing.
window.xtDonut = {
  toggle(row) {
    row.classList.toggle('is-off');
    row.setAttribute('aria-pressed', row.classList.contains('is-off') ? 'false' : 'true');
    this.render(row.closest('.xt-donut-wrap'));
  },
  toggleSegment(segment) {
    const wrap = segment.closest('.xt-donut-wrap');
    this.toggle(wrap.querySelector(`.xt-legend-row[data-i="${segment.dataset.i}"]`));
  },
  reset(button) {
    const wrap = button.closest('.xt-donut-wrap');
    wrap.querySelectorAll('.xt-legend-row.is-off').forEach((row) => {
      row.classList.remove('is-off');
      row.setAttribute('aria-pressed', 'true');
    });
    this.render(wrap);
  },
  render(wrap) {
    const rows = [...wrap.querySelectorAll('.xt-legend-row')];
    const on = rows.filter((row) => !row.classList.contains('is-off'));
    const total = on.reduce((sum, row) => sum + parseFloat(row.dataset.v), 0);
    const format = (value) => `${value.toFixed(2)} ${wrap.dataset.cur}`;
    let offset = 0;
    rows.forEach((row) => {
      const segment = wrap.querySelector(`circle[data-i="${row.dataset.i}"]`);
      const off = row.classList.contains('is-off');
      const pct = off || !total ? 0 : (parseFloat(row.dataset.v) / total) * 100;
      const drawn = Math.max(pct - (pct > 2 && on.length > 1 ? 0.8 : 0), 0);
      segment.setAttribute('stroke-dasharray', `${drawn} ${100 - drawn}`);
      segment.setAttribute('stroke-dashoffset', `${-offset}`);
      offset += pct;
      row.querySelector('.pct').textContent = off ? '–' : `${Math.round(pct)}%`;
    });
    const filtered = on.length !== rows.length;
    wrap.classList.toggle('is-filtered', filtered);
    wrap.querySelector('.xt-donut-center b').textContent = format(total);
    wrap.querySelector('.xt-donut-center span').textContent = filtered ? `${on.length} of ${rows.length}` : 'Total';
    const target = wrap.dataset.target || 'expenses';
    const tile = document.querySelector(`.xt-${target}-value`);
    if (tile) tile.textContent = format(total);
    const label = document.querySelector(`.xt-${target}-label`);
    if (label) label.textContent = filtered ? `${wrap.dataset.label} · selected` : wrap.dataset.label;
  },
};
