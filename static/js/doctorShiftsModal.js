// Doctor picker for the "Escala por Médico" views (base and month).
// Opened from the Bases / Meses navbar menus via .open-doctor-shifts-modal links.
document.addEventListener("DOMContentLoaded", function () {
  const modal = document.getElementById("doctorShiftsModal");
  if (!modal) return;

  const title       = document.getElementById("doctorShiftsModalLabel");
  const filterInput = document.getElementById("doctorShiftsFilter");
  const doctorSel   = document.getElementById("doctorShiftsSelect");
  const monthGroup  = document.getElementById("doctorShiftsMonthGroup");
  const monthSel    = document.getElementById("doctorShiftsMonth");
  const yearSel     = document.getElementById("doctorShiftsYear");
  const submitBtn   = document.getElementById("doctorShiftsSubmit");

  let mode = "base";
  let doctors = [];
  let doctorsLoaded = false;

  const monthNamesPt = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
  ];

  const addOption = (select, value, text, selected = false) => {
    const opt = document.createElement("option");
    opt.value = String(value);
    opt.textContent = text;
    opt.selected = selected;
    select.appendChild(opt);
  };

  // Month / year defaults: today, overridden by the app's current month.
  const now = new Date();
  monthNamesPt.forEach((name, i) => addOption(monthSel, i + 1, name, i === now.getMonth()));
  for (let y = 2025; y <= 2031; y++) addOption(yearSel, y, y, y === now.getFullYear());

  fetch("/api/months/current")
    .then(r => (r.ok ? r.json() : null))
    .then(m => {
      if (m && typeof m.number === "number" && typeof m.year === "number") {
        monthSel.value = String(m.number);
        yearSel.value = String(m.year);
      }
    })
    .catch(err => console.warn("Current month fetch failed; keeping defaults.", err));

  const normalize = s =>
    String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  const renderDoctors = () => {
    const term = normalize(filterInput.value.trim());
    const previous = doctorSel.value;
    doctorSel.innerHTML = "";

    doctors
      .filter(d => !term || normalize(d.name).includes(term) || normalize(d.crm).includes(term))
      .forEach(d => addOption(doctorSel, d.crm, `${d.name} (${d.crm})`, d.crm === previous));

    if (!doctorSel.value && doctorSel.options.length > 0) {
      doctorSel.options[0].selected = true;
    }
  };

  const loadDoctors = async () => {
    if (doctorsLoaded) return;
    doctorSel.innerHTML = "";
    addOption(doctorSel, "", "Carregando…");
    try {
      const r = await fetch("/api/users/");
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      doctors = await r.json();
      doctorsLoaded = true;
      renderDoctors();
    } catch (err) {
      console.warn("Users fetch failed.", err);
      doctorSel.innerHTML = "";
      addOption(doctorSel, "", "Erro ao carregar médicos");
    }
  };

  document.querySelectorAll(".open-doctor-shifts-modal").forEach(el => {
    el.addEventListener("click", function () {
      mode = this.getAttribute("data-mode") === "month" ? "month" : "base";
      title.textContent = mode === "month" ? "Escala por Médico (Mês)" : "Escala por Médico (Bases)";
      monthGroup.style.display = mode === "month" ? "" : "none";
      loadDoctors();
    });
  });

  modal.addEventListener("shown.bs.modal", () => filterInput.focus());

  filterInput.addEventListener("input", renderDoctors);
  filterInput.addEventListener("keydown", e => {
    if (e.key === "Enter") {
      e.preventDefault();
      submitBtn.click();
    }
  });
  doctorSel.addEventListener("dblclick", () => submitBtn.click());

  submitBtn.addEventListener("click", () => {
    const crm = doctorSel.value;
    if (!crm) {
      alert("Selecione um médico.");
      return;
    }

    const crmPart = encodeURIComponent(crm);
    const path = mode === "month"
      ? `/shifts/doctortable/${crmPart}/${monthSel.value}/${yearSel.value}/`
      : `/shifts/doctortable/${crmPart}/`;

    window.location.href = new URL(path, window.location.origin).toString();
  });
});
