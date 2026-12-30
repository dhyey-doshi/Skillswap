import { apiRequest, getCurrentStudent, getToken } from "./api.js";

let requestModal;

function showAlert(message, type = "warning") {
  const box = document.getElementById("market-alert");
  box.textContent = message;
  box.className = `alert alert-${type}`;
}

function hideAlert() {
  document.getElementById("market-alert").className = "alert d-none";
}

function renderListings(listings) {
  const grid = document.getElementById("listings-grid");
  if (!listings.length) {
    grid.innerHTML = `<div class="col-12"><div class="alert alert-light border">No matching skills or teachers found.</div></div>`;
    return;
  }

  grid.innerHTML = listings
    .map(
      (item) => `
    <div class="col-md-6 col-lg-4">
      <div class="card h-100 shadow-sm">
        <div class="card-body d-flex flex-column">
          <div class="d-flex justify-content-between align-items-start mb-2">
            <span class="badge text-bg-secondary">${item.category_name}</span>
            <span class="badge text-bg-light">${item.proficiency}</span>
          </div>
          <h5 class="card-title mb-1">${item.skill_name}</h5>
          <p class="text-muted small mb-2">Teacher: <strong>${item.full_name}</strong></p>
          <p class="card-text small flex-grow-1">${item.bio || "Peer mentor available for sessions."}</p>
          <div class="small text-muted mt-2 mb-2">
            Mode: ${item.preferred_mode} • Languages: ${item.languages}
          </div>
          <button
            class="btn btn-outline-primary btn-sm mt-auto"
            data-req-teacher="${item.teacher_id}"
            data-req-skill="${item.skill_id}"
            data-req-name="${item.full_name}"
            data-req-skill-name="${item.skill_name}"
            data-req-score="0"
            data-req-reasons=""
          >Request Session</button>
        </div>
      </div>
    </div>`
    )
    .join("");
}

function renderMatches(matches) {
  const section = document.getElementById("matches-section");
  const grid = document.getElementById("matches-grid");
  section.classList.remove("d-none");

  if (!matches.length) {
    grid.innerHTML = `<div class="col-12"><div class="alert alert-info">No teachers found for this skill yet.</div></div>`;
    return;
  }

  grid.innerHTML = matches
    .map(
      (m) => `
    <div class="col-md-6">
      <div class="card h-100 border-primary shadow-sm">
        <div class="card-body">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h5 class="card-title mb-0">${m.full_name}</h5>
            <span class="badge text-bg-primary fs-6">Match: ${m.score}/100</span>
          </div>
          <p class="text-muted small mb-2">${m.skill_name} (${m.proficiency}) • ${m.preferred_mode} • ${m.languages}</p>
          <ul class="small mb-2 ps-3">
            ${m.reasons.map((r) => `<li>${r}</li>`).join("")}
          </ul>
          <button
            class="btn btn-primary btn-sm"
            data-req-teacher="${m.teacher_id}"
            data-req-skill="${m.skill_id}"
            data-req-name="${m.full_name}"
            data-req-skill-name="${m.skill_name}"
            data-req-score="${m.score}"
            data-req-reasons="${m.reasons.join("; ")}"
          >Request Session</button>
        </div>
      </div>
    </div>`
    )
    .join("");
}

async function loadListings() {
  const q = encodeURIComponent(document.getElementById("search-input").value.trim());
  const cat = encodeURIComponent(document.getElementById("category-filter").value);
  const mode = encodeURIComponent(document.getElementById("mode-filter").value);

  const data = await apiRequest("GET", `/marketplace/listings?q=${q}&category_id=${cat}&mode=${mode}`);
  renderListings(data.listings);

  const catSelect = document.getElementById("category-filter");
  if (catSelect.options.length === 1 && data.categories) {
    data.categories.forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c.category_id;
      opt.textContent = c.name;
      catSelect.appendChild(opt);
    });
  }
}

async function initMarketplace() {
  const student = getCurrentStudent();
  const navLink = document.getElementById("nav-profile-link");
  if (student) {
    navLink.href = "profile.html";
    navLink.textContent = `Profile (${student.full_name})`;
  }

  try {
    const [skillsRes] = await Promise.all([apiRequest("GET", "/skills"), loadListings()]);
    const matchSelect = document.getElementById("match-skill-select");
    matchSelect.innerHTML = skillsRes.skills
      .map((s) => `<option value="${s.skill_id}">${s.name} (${s.category_name})</option>`)
      .join("");
  } catch (err) {
    showAlert(err.message, "danger");
  }
}

document.getElementById("filter-btn").addEventListener("click", loadListings);
document.getElementById("search-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter") loadListings();
});

document.getElementById("find-matches-btn").addEventListener("click", async () => {
  hideAlert();
  if (!getToken()) {
    showAlert("Please log in first to run personalized rule-based matching.");
    return;
  }
  const skillId = document.getElementById("match-skill-select").value;
  try {
    const data = await apiRequest("GET", `/marketplace/matches?skill_id=${skillId}`);
    renderMatches(data.matches);
  } catch (err) {
    showAlert(err.message, "danger");
  }
});

document.getElementById("clear-matches-btn").addEventListener("click", () => {
  document.getElementById("matches-section").classList.add("d-none");
  hideAlert();
});

document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-req-teacher]");
  if (!btn) return;
  if (!getToken()) {
    showAlert("Please log in first to send a learning request.");
    return;
  }
  document.getElementById("req-teacher-id").value = btn.dataset.reqTeacher;
  document.getElementById("req-skill-id").value = btn.dataset.reqSkill;
  document.getElementById("req-score").value = btn.dataset.reqScore;
  document.getElementById("req-reasons").value = btn.dataset.reqReasons;
  document.getElementById("req-summary").textContent = `Requesting ${btn.dataset.reqSkillName} with ${btn.dataset.reqName}`;
  requestModal.show();
});

document.getElementById("request-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await apiRequest("POST", "/requests", {
      teacher_id: Number(document.getElementById("req-teacher-id").value),
      skill_id: Number(document.getElementById("req-skill-id").value),
      match_score: Number(document.getElementById("req-score").value),
      match_reasons: document.getElementById("req-reasons").value,
      proposed_message: document.getElementById("req-message").value.trim(),
    });
    requestModal.hide();
    document.getElementById("req-message").value = "";
    showAlert("Learning request sent! Track it on the Sessions page.", "success");
  } catch (err) {
    showAlert(err.message, "danger");
  }
});

document.addEventListener("DOMContentLoaded", () => {
  requestModal = new bootstrap.Modal(document.getElementById("requestModal"));
  initMarketplace();
});
