// Renders the side list for a selected day.

const WEEKDAYS = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];

const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
));

const KEBAB_ICON = `
  <span class="kebab-toggle" aria-hidden="true">
    <svg viewBox="0 0 16 16"><circle cx="8" cy="3" r="1.4"/><circle cx="8" cy="8" r="1.4"/><circle cx="8" cy="13" r="1.4"/></svg>
  </span>`;

function dayTitle(year, monthNumber, day) {
  // Days >= the month's start day belong to the previous calendar month.
  const firstTag = document.querySelector('.calendar td[data-day] .cal-month-tag');
  const firstDay = +(firstTag?.closest('td')?.dataset.day || 1);
  let m = monthNumber - 1; // 0-based
  let y = year;
  if (firstDay > 1 && day >= firstDay) {
    m -= 1;
    if (m < 0) { m = 11; y -= 1; }
  }
  const d = new Date(y, m, day);
  const monthName = d.toLocaleDateString('pt-BR', { month: 'long' });
  return { weekday: WEEKDAYS[d.getDay()], label: `${day} de ${monthName}` };
}

export function renderDaySchedule(containerId, { openCenter, year, monthNumber, day, schedule, currentUserCrm }) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const ulAttrs = `
    data-open-center="${esc(openCenter)}"
    data-year="${esc(year)}"
    data-month-number="${esc(monthNumber)}"
    data-day="${esc(day)}"`;

  const { weekday, label } = dayTitle(year, monthNumber, day);
  const list = schedule || [];

  const header = `
    <div class="cal-day-header">
      <div>
        <span class="cal-day-weekday">${weekday}</span>
        <span class="cal-day-label">${esc(label)}</span>
      </div>
      <span class="tcp-chip">${list.length} médico${list.length === 1 ? '' : 's'}</span>
    </div>`;

  const includeLink = `
    <a href="#" class="cal-include" data-action="include">
      <span class="cal-include-icon" aria-hidden="true">+</span>
      <span>Solicitar inclusão neste dia</span>
    </a>`;

  const items = list.map(({ name, crm, shifts, cardLine }) => {
    const hours = shifts || String(cardLine || '').split('<br>').slice(1);
    const isMine = currentUserCrm && String(crm) === String(currentUserCrm);
    return `
    <li class="card doctor-card${isMine ? ' is-mine' : ''}" data-crm="${esc(crm)}" tabindex="0">
      <div class="doctor-body">
        <span class="doctor-name"><span class="doctor-name-text">${esc(name)}</span>${isMine ? '<span class="doctor-you">você</span>' : ''}</span>
        <span class="doctor-hours">${hours.map(h => `<span class="hour-chip">${esc(h).replace(' - ', ' – ')}</span>`).join('')}</span>
      </div>
      ${KEBAB_ICON}
      <div class="kebab-menu">
        <div class="kebab-content">
          <a href="#" data-action="exclude">Exclusão</a>
          <a href="#" data-action="donate">Doação</a>
          <a href="#" data-action="exchange" class="disabled">Troca</a>
        </div>
      </div>
    </li>`;
  }).join('');

  const body = list.length
    ? `<ul class="cal-cards" ${ulAttrs}>${items}</ul>`
    : `<div class="cal-empty cal-empty-sm"><p class="mb-0">Ninguém escalado neste dia.</p></div>`;

  container.innerHTML = `${header}${includeLink}${body}`;
}

/** Utility to clear “active” card and hide all kebab menus */
export function resetKebabUI() {
  document.querySelectorAll('.kebab-content').forEach(menu => (menu.style.display = 'none'));
  document.querySelectorAll('#dictData .card').forEach(li => li.classList.remove('active'));
}
