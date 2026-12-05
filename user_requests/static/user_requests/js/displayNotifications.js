(function () {
  const LIST = "/api/notifications/";
  const RESPOND = (id) => `/api/notifications/${id}/respond/`; // POST {action:"accept"|"refuse"}
  const DELETE = (id) => `/api/notifications/${id}/`;           // DELETE (archive for user)
  const MARK_READ = (id) => `/api/notifications/${id}/read/`;   // PATCH {is_read:true}
  const csrftoken = (document.cookie.match('(^|;)\\s*csrftoken\\s*=\\s*([^;]+)')||[]).pop()||"";
  const listEl = document.getElementById("notifList");

  const countEl = document.getElementById("notifCount");
  const PENDING_KINDS = ["action", "mass_action", "cancel"];
  let current = [];
  let filter = "all";
  let freshIds = new Set(); // unread when this page opened: keep highlighted

  const KIND = {
    action:      { label: "Ação necessária", icon: "M8 3.5v5M8 11.5v.5" },
    mass_action: { label: "Oferta aberta",   icon: "M3 8h10M8 3v10" },
    cancel:      { label: "Sua solicitação", icon: "M8 4.5V8l2.5 1.5" },
    error:       { label: "Erro",            icon: "M5 5l6 6M11 5l-6 6" },
    info:        { label: "Aviso",           icon: "M8 7.5v4M8 4.5v.5" },
  };

  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));

  function relTime(date) {
    const diff = (Date.now() - date.getTime()) / 1000;
    if (diff < 60) return "agora";
    if (diff < 3600) return `há ${Math.floor(diff / 60)} min`;
    if (diff < 86400) return `há ${Math.floor(diff / 3600)} h`;
    return date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  }

  function dayLabel(date) {
    const start = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    const days = Math.round((start(new Date()) - start(date)) / 86400000);
    if (days === 0) return "Hoje";
    if (days === 1) return "Ontem";
    return date.toLocaleDateString("pt-BR", {
      weekday: "long", day: "numeric", month: "long",
      ...(date.getFullYear() !== new Date().getFullYear() ? { year: "numeric" } : {}),
    });
  }

  function actionsFor(n) {
    switch (n.kind) {
      case "action":
      case "mass_action":
        return `
          <button class="notif-btn notif-btn-accept" data-act="accept" data-id="${n.id}">Aceitar</button>
          <button class="notif-btn notif-btn-refuse" data-act="refuse" data-id="${n.id}">Recusar</button>`;
      case "cancel":
        return `<button class="notif-btn notif-btn-cancel" data-act="cancel" data-id="${n.id}">Cancelar solicitação</button>`;
      default:
        return `<button class="notif-btn notif-btn-ghost" data-act="delete" data-id="${n.id}" title="Excluir notificação">Excluir</button>`;
    }
  }

  function card(n) {
    const kind = KIND[n.kind] ? n.kind : "info";
    const meta = KIND[kind];
    const date = new Date(n.created_at);
    const isNew = freshIds.has(n.id);
    const link = n.url ? `<a href="${esc(n.url)}" class="stretched-link" aria-label="Abrir"></a>` : "";

    return `
      <article class="notif-card kind-${kind}${isNew ? " is-new" : ""}" data-notif-id="${n.id}">
        <span class="notif-icon" aria-hidden="true">
          <svg viewBox="0 0 16 16"><path d="${meta.icon}"/></svg>
        </span>
        <div class="notif-main">
          <div class="notif-head">
            <h3 class="notif-title">${esc(n.title)}</h3>
            ${isNew ? '<span class="notif-new">Nova</span>' : ""}
            <time class="notif-time" datetime="${esc(n.created_at)}" title="${esc(date.toLocaleString("pt-BR"))}">${relTime(date)}</time>
          </div>
          <span class="notif-kind">${meta.label}</span>
          <p class="notif-body">${esc(n.body)}</p>
          <div class="notif-actions">${actionsFor(n)}</div>
        </div>
        ${link}
      </article>`;
  }

  function emptyState() {
    const msg = {
      all: "Nenhuma notificação por aqui.",
      pending: "Nada pendente. Tudo em dia!",
      info: "Nenhum aviso.",
    }[filter];
    return `
      <div class="notif-empty">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15L6 16Z"/><path d="M10 20.5a2 2 0 0 0 4 0"/></svg>
        <p>${msg}</p>
      </div>`;
  }

  function render() {
    const pending = current.filter(n => PENDING_KINDS.includes(n.kind));
    const total = current.length;
    countEl.textContent = `${total} ${total === 1 ? "notificação" : "notificações"}`;
    const pendingCount = document.querySelector('[data-count="pending"]');
    if (pendingCount) pendingCount.textContent = pending.length || "";

    const items = filter === "all" ? current
      : filter === "pending" ? pending
      : current.filter(n => !PENDING_KINDS.includes(n.kind));

    if (!items.length) {
      listEl.innerHTML = emptyState();
      return;
    }

    let html = "";
    let lastLabel = null;
    for (const n of items) {
      const label = dayLabel(new Date(n.created_at));
      if (label !== lastLabel) {
        if (lastLabel !== null) html += "</div></section>";
        html += `<section class="notif-group"><h2 class="notif-group-title">${esc(label)}</h2><div class="notif-group-items">`;
        lastLabel = label;
      }
      html += card(n);
    }
    html += "</div></section>";
    listEl.innerHTML = html;
  }

  document.querySelectorAll(".notif-filter").forEach(btn => {
    btn.addEventListener("click", () => {
      filter = btn.dataset.filter;
      document.querySelectorAll(".notif-filter").forEach(b => {
        b.classList.toggle("is-active", b === btn);
        b.setAttribute("aria-selected", b === btn ? "true" : "false");
      });
      render();
    });
  });

  async function load() {
    let data;
    try {
      const res = await fetch(LIST, { credentials: "same-origin" });
      data = await res.json();
    } catch (err) {
      listEl.innerHTML = `<div class="notif-empty"><p>Não foi possível carregar as notificações.</p></div>`;
      return;
    }

    current = Array.isArray(data) ? data : [];
    const unreadIds = current.filter(n => !n.is_read).map(n => n.id);
    unreadIds.forEach(id => freshIds.add(id));

    // Render first so "seen" means actually visible to the user
    render();

    // Mark unread as read; they stay highlighted until the page is left
    if (unreadIds.length) await markSeen(unreadIds);
  }

  async function post(url, payload = {}) {
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrftoken,
      },
      credentials: "same-origin",
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      let errorMessage = "An unexpected error occurred.";

      try {
        // clone() prevents consuming the original response body
        const errorData = await response.clone().json();
        errorMessage = extractErrorMessage(errorData);
      } catch {
        // Backend did not return valid JSON
        const text = await response.clone().text();

        if (text) {
          errorMessage = text;
        }
      }

      showPageMessage(errorMessage, "error");
    }

    return response;
  } catch (error) {
    // Handles network failures, server unreachable, etc.
    showPageMessage(
      "Could not connect to the server. Please try again.",
      "danger"
    );

    throw error;
  }
}

function extractErrorMessage(errorData) {
  if (!errorData) {
    return "An unexpected error occurred.";
  }

  // Example: { "detail": "Permission denied." }
  if (typeof errorData.detail === "string") {
    return errorData.detail;
  }

  // Example: { "error": "Something went wrong." }
  if (typeof errorData.error === "string") {
    return errorData.error;
  }

  // Example: { "non_field_errors": ["This request already exists."] }
  if (Array.isArray(errorData.non_field_errors)) {
    return errorData.non_field_errors.join(" ");
  }

  // Example:
  // {
  //   "requestee": ["This user is unavailable."],
  //   "shift": ["This field is required."]
  // }
  if (typeof errorData === "object") {
    return Object.entries(errorData)
      .map(([field, messages]) => {
        const formattedField = field
          .replaceAll("_", " ")
          .replace(/^\w/, letter => letter.toUpperCase());

        const message = Array.isArray(messages)
          ? messages.join(" ")
          : String(messages);

        return `${formattedField}: ${message}`;
      })
      .join("\n");
  }

  return String(errorData);
}

  async function patch(url, payload) {
    return fetch(url, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrftoken },
      credentials: "same-origin",
      body: JSON.stringify(payload || {})
    });
  }
  async function del(url) {
    return fetch(url, {
      method: "DELETE",
      headers: { "X-CSRFToken": csrftoken },
      credentials: "same-origin"
    });
  }

  async function markSeen(ids) {
    // If your API supports bulk (e.g., /read_all/), use that here.
    // Otherwise, fan out PATCHes per-id:
    const tasks = ids.map(id => patch(MARK_READ(id), { is_read: true }));
    await Promise.allSettled(tasks);
  }

  // Delegate actions (no mark-read here anymore)
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-act]");
    if (!btn) return;
    const id = btn.dataset.id;
    const act = btn.dataset.act;
    btn.closest(".notif-actions")?.querySelectorAll("button").forEach(b => (b.disabled = true));
    btn.closest(".notif-card")?.classList.add("is-busy");
    try {
      if (act === "accept" || act === "refuse" || act === "cancel") {
        await post(RESPOND(id), { action: act });
      } else if (act === "delete") {
        await del(DELETE(id));
      }
    } finally {
      load();
    }
  });

  // If the tab was opened in background, mark when it becomes visible
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") load();
  });

  load();
})();
