import { apiRequest, getCurrentStudent, getToken } from "./api.js";

if (!getToken()) {
  window.location.href = "auth.html";
}

const currentStudent = getCurrentStudent();
let scheduleModal;
let reviewModal;

function showAlert(message, type = "success") {
  const box = document.getElementById("sessions-alert");
  box.textContent = message;
  box.className = `alert alert-${type}`;
}

function renderIncoming(pending, history) {
  const container = document.getElementById("incoming-list");
  const all = [...pending, ...history];
  if (!all.length) {
    container.innerHTML = `<p class="text-muted small mb-0">No incoming requests yet.</p>`;
    return;
  }

  container.innerHTML = all
    .map(
      (r) => `
    <div class="border rounded p-3 mb-2">
      <div class="d-flex justify-content-between align-items-center">
        <strong>${r.learner_name}</strong>
        <span class="badge text-bg-secondary">${r.status}</span>
      </div>
      <div class="small text-muted">Skill: ${r.skill_name} (Match: ${r.match_score}/100)</div>
      ${r.proposed_message ? `<p class="small mt-1 mb-2">"${r.proposed_message}"</p>` : ""}
      ${
        r.status === "pending"
          ? `<div class="d-flex gap-2 mt-2">
               <button class="btn btn-success btn-sm" data-accept="${r.match_id}">Accept &amp; Schedule</button>
               <button class="btn btn-outline-danger btn-sm" data-reject="${r.match_id}">Reject</button>
             </div>`
          : ""
      }
    </div>`
    )
    .join("");
}

function renderOutgoing(outgoing) {
  const container = document.getElementById("outgoing-list");
  if (!outgoing.length) {
    container.innerHTML = `<p class="text-muted small mb-0">No outgoing requests yet.</p>`;
    return;
  }

  container.innerHTML = outgoing
    .map(
      (r) => `
    <div class="border rounded p-3 mb-2">
      <div class="d-flex justify-content-between align-items-center">
        <strong>${r.teacher_name}</strong>
        <span class="badge text-bg-secondary">${r.status}</span>
      </div>
      <div class="small text-muted">Skill: ${r.skill_name}</div>
      ${
        r.status === "pending"
          ? `<button class="btn btn-outline-secondary btn-sm mt-2" data-cancel-req="${r.match_id}">Cancel Request</button>`
          : ""
      }
    </div>`
    )
    .join("");
}

function renderSessions(sessions) {
  const container = document.getElementById("sessions-list");
  if (!sessions.length) {
    container.innerHTML = `<p class="text-muted small mb-0">No scheduled or completed sessions yet.</p>`;
    return;
  }

  container.innerHTML = sessions
    .map((s) => {
      const role = currentStudent && s.teacher_id === currentStudent.student_id ? "Teaching" : "Learning";
      const peer = role === "Teaching" ? s.learner_name : s.teacher_name;
      return `
      <div class="border rounded p-3 mb-2">
        <div class="d-flex justify-content-between align-items-center">
          <div>
            <strong>${s.skill_name}</strong> with <strong>${peer}</strong>
            <span class="badge text-bg-light ms-1">${role}</span>
          </div>
          <span class="badge text-bg-primary">${s.status}</span>
        </div>
        <div class="small text-muted mt-1">
          When: ${s.scheduled_start} (${s.duration_minutes} mins, ${s.mode})
          ${s.meeting_link ? ` • Link: ${s.meeting_link}` : ""}
        </div>
        <div class="d-flex gap-2 mt-2">
          ${
            s.status === "scheduled"
              ? `<button class="btn btn-success btn-sm" data-complete-ses="${s.session_id}">Mark Completed</button>
                 <button class="btn btn-outline-danger btn-sm" data-cancel-ses="${s.session_id}">Cancel</button>`
              : ""
          }
          ${
            s.status === "completed" && !s.has_reviewed
              ? `<button class="btn btn-outline-primary btn-sm" data-review-ses="${s.session_id}">Leave Review</button>`
              : s.has_reviewed
              ? `<span class="small text-success align-self-center">Reviewed ✓</span>`
              : ""
          }
        </div>
      </div>`;
    })
    .join("");
}

async function loadAll() {
  try {
    const [reqData, sesData] = await Promise.all([
      apiRequest("GET", "/requests"),
      apiRequest("GET", "/sessions"),
    ]);
    renderIncoming(reqData.incoming_pending, reqData.incoming_history);
    renderOutgoing(reqData.outgoing);
    renderSessions(sesData.sessions);
  } catch (err) {
    showAlert(err.message, "danger");
  }
}

document.addEventListener("click", async (e) => {
  const { accept, reject, cancelReq, completeSes, cancelSes, reviewSes } = e.target.dataset;
  try {
    if (accept) {
      document.getElementById("sched-match-id").value = accept;
      scheduleModal.show();
    } else if (reject) {
      await apiRequest("POST", `/requests/${reject}/respond`, { action: "reject" });
      showAlert("Request rejected.");
      await loadAll();
    } else if (cancelReq) {
      await apiRequest("POST", `/requests/${cancelReq}/respond`, { action: "cancel" });
      showAlert("Request cancelled.");
      await loadAll();
    } else if (completeSes) {
      await apiRequest("PATCH", `/sessions/${completeSes}/status`, { status: "completed" });
      showAlert("Session marked completed!");
      await loadAll();
    } else if (cancelSes) {
      await apiRequest("PATCH", `/sessions/${cancelSes}/status`, { status: "cancelled" });
      showAlert("Session cancelled.");
      await loadAll();
    } else if (reviewSes) {
      document.getElementById("rev-session-id").value = reviewSes;
      reviewModal.show();
    }
  } catch (err) {
    showAlert(err.message, "danger");
  }
});

document.getElementById("schedule-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const matchId = document.getElementById("sched-match-id").value;
  try {
    await apiRequest("POST", `/requests/${matchId}/respond`, {
      action: "accept",
      scheduled_start: document.getElementById("sched-start").value,
      duration_minutes: Number(document.getElementById("sched-duration").value),
      mode: document.getElementById("sched-mode").value,
      meeting_link: document.getElementById("sched-link").value.trim(),
    });
    scheduleModal.hide();
    showAlert("Session accepted and scheduled!");
    await loadAll();
  } catch (err) {
    showAlert(err.message, "danger");
  }
});

document.getElementById("review-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const sessionId = document.getElementById("rev-session-id").value;
  try {
    await apiRequest("POST", `/sessions/${sessionId}/review`, {
      rating: Number(document.getElementById("rev-rating").value),
      comment: document.getElementById("rev-comment").value.trim(),
    });
    reviewModal.hide();
    showAlert("Review submitted!");
    await loadAll();
  } catch (err) {
    showAlert(err.message, "danger");
  }
});

document.addEventListener("DOMContentLoaded", () => {
  scheduleModal = new bootstrap.Modal(document.getElementById("scheduleModal"));
  reviewModal = new bootstrap.Modal(document.getElementById("reviewModal"));
  loadAll();
});
