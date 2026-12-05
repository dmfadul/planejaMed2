// controllers/calendar.js
// Owns state + event wiring for the calendar table and action clicks.

import { fetchDaySchedule } from '../data/days.js';
import { renderDaySchedule, resetKebabUI } from '../ui/dayList.js';
import { processCalRequest } from './requests.js'; // from earlier split
import { processSchRequest } from './requests.js'; // from earlier split


const state = {
  openCenter: null,
  year: null,
  monthNumber: null,
  day: null, // currently selected day
};

export function initCalendar({
  calendarSelector = '.calendar',
  dictContainerId = 'dictData',
  dataElId = 'calendarData',
} = {}) {
  // Bootstrap state from #calendarData
  const dataEl = document.getElementById(dataElId);
  if (!dataEl) return;

  state.openCenter  = dataEl.dataset.openCenter;
  state.monthNumber = parseInt(dataEl.dataset.monthNumber, 10);
  state.year        = parseInt(dataEl.dataset.year, 10);
  state.currentUserCrm = dataEl.dataset.currentUserCrm;

  // Center picker navigates to that center's calendar
  const picker = document.getElementById('cal-center-picker');
  picker?.addEventListener('change', () => { window.location.href = picker.value; });

  // Calendar day click
  const calendarTable = document.querySelector(calendarSelector);
  if (calendarTable) {
    calendarTable.addEventListener('click', (e) => onCalendarClick(e, dictContainerId));
    calendarTable.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        onCalendarClick(e, dictContainerId);
      }
    });
  }

  // Action click + kebab toggle (global delegation)
  document.addEventListener('click', (event) => onDocumentClick(event, dictContainerId));
}

export function initSchedule({dictContainerId='dictData'} = {}) {
  document.addEventListener('click', (event) => onDocumentClickSchedule(event, dictContainerId));
}

async function onCalendarClick(e, dictContainerId) {
  const td = e.target.closest('td[data-day]');
  if (!td) return;

  document.querySelectorAll('.calendar td').forEach(el => el.classList.remove('day-clicked'));
  td.classList.add('day-clicked');

  state.day = parseInt(td.dataset.day, 10);
  const container = document.getElementById(dictContainerId);
  container?.classList.add('is-loading');

  try {
    const data = await fetchDaySchedule({
      center: state.openCenter,
      year: state.year,
      monthNumber: state.monthNumber,
      day: state.day,
    });
    renderDaySchedule(dictContainerId, {
      openCenter: state.openCenter,
      year: state.year,
      monthNumber: state.monthNumber,
      day: state.day,
      schedule: data.schedule || [],
      currentUserCrm: state.currentUserCrm,
      monthShort: td.querySelector('.cal-month-tag')?.textContent || '',
    });
  } catch (err) {
    console.error('Fetch error (day schedule):', err);
  } finally {
    container?.classList.remove('is-loading');
  }
}

function onDocumentClickSchedule(event, dictContainerId) {
  // Always reset first
  resetKebabUI();

  const card = event.target.closest('.card');
  if (card) {
    const kebab = card.querySelector('.kebab-content');
    if (kebab) {
      kebab.style.display = 'block';
      card.classList.add('active');
    }
  }

  const link = event.target.closest('a[data-action]');
  if (!link) return;
  event.preventDefault();

  const action = "SCH" + link.dataset.action;
  let shiftId = null;
  let center = null;
  let day = null;
  let str_hour = null;
  let end_hour = null;
  
  if (action !== "SCHinclude" && card) {
    const d = card.dataset;
    shiftId = d.shiftId || null;
    center = d.center || null;
    day = d.day ? parseInt(d.day, 10) : null;
    str_hour = parseInt(d.startHour, 10);
    end_hour = parseInt(d.endHour, 10);
  }

  processSchRequest(
    action,
    shiftId,
    center,
    day,
    str_hour,
    end_hour
  );
}

function onDocumentClick(event, dictContainerId) {
  // Always reset first
  resetKebabUI();

  const card = event.target.closest('.card');
  if (card) {
    const kebab = card.querySelector('.kebab-content');
    if (kebab) {
      kebab.style.display = 'block';
      card.classList.add('active');
    }
  }

  const link = event.target.closest('a[data-action]');
  if (!link) return;
  event.preventDefault();

  const action = link.dataset.action;
  const crm    = card?.dataset.crm || null;

  // Guard: do nothing if no day selected yet
  if (!state.day) return;

  processCalRequest(
    crm,
    action,
    state.openCenter,
    state.year,
    state.monthNumber,
    state.day
  );
}
