import { apiRequest, clearAuthSession, getToken, setAuthSession } from "./api.js";

if (!getToken()) {
  window.location.href = "auth.html";
}

let allSkills = [];
let teachSkills = [];
let learnInterests = [];
let availability = [];

function showAlert(message, type = "success") {
  const box = document.getElementById("profile-alert");
  box.textContent = message;
  box.className = `alert alert-${type}`;
}

function renderLists() {
  const teachUl = document.getElementById("teach-list");
  teachUl.innerHTML = teachSkills.length
    ? teachSkills
        .map(
          (s, idx) => `
      <li class="list-group-item d-flex justify-content-between align-items-center px-0">
        <span>${s.skill_name} <span class="badge text-bg-light">${s.proficiency}</span></span>
        <button class="btn btn-sm btn-link text-danger p-0" data-remove-teach="${idx}">Remove</button>
      </li>`
        )
        .join("")
    : `<li class="list-group-item text-muted px-0">No teach skills added yet.</li>`;

  const learnUl = document.getElementById("learn-list");
  learnUl.innerHTML = learnInterests.length
    ? learnInterests
        .map(
          (s, idx) => `
      <li class="list-group-item d-flex justify-content-between align-items-center px-0">
        <span>${s.skill_name} <span class="badge text-bg-light">${s.target_level}</span></span>
        <button class="btn btn-sm btn-link text-danger p-0" data-remove-learn="${idx}">Remove</button>
      </li>`
        )
        .join("")
    : `<li class="list-group-item text-muted px-0">No learning goals added yet.</li>`;

  const availUl = document.getElementById("avail-list");
  availUl.innerHTML = availability.length
    ? availability
        .map(
          (a, idx) => `
      <li class="list-group-item d-flex justify-content-between align-items-center px-0">
        <span>${a.day_of_week}: ${a.start_time} – ${a.end_time}</span>
        <button class="btn btn-sm btn-link text-danger p-0" data-remove-avail="${idx}">Remove</button>
      </li>`
        )
        .join("")
    : `<li class="list-group-item text-muted px-0">No availability slots added yet.</li>`;
}

async function initProfile() {
  try {
    const [skillsRes, profileRes] = await Promise.all([
      apiRequest("GET", "/skills"),
      apiRequest("GET", "/profile/me"),
    ]);

    allSkills = skillsRes.skills;
    const select = document.getElementById("skill-select");
    select.innerHTML = allSkills
      .map((s) => `<option value="${s.skill_id}">${s.name} (${s.category_name})</option>`)
      .join("");

    const st = profileRes.student;
    document.getElementById("nav-student-name").textContent = st.full_name;
    document.getElementById("prof-name").value = st.full_name;
    document.getElementById("prof-email").value = st.email;
    document.getElementById("prof-bio").value = st.bio;
    document.getElementById("prof-languages").value = st.languages;
    document.getElementById("prof-mode").value = st.preferred_mode;

    teachSkills = profileRes.teach_skills;
    learnInterests = profileRes.learn_interests;
    availability = profileRes.availability;
    renderLists();
  } catch (err) {
    if (err.message.toLowerCase().includes("token") || err.message.toLowerCase().includes("session")) {
      clearAuthSession();
      window.location.href = "auth.html";
      return;
    }
    showAlert(err.message, "danger");
  }
}

document.getElementById("logout-btn").addEventListener("click", () => {
  clearAuthSession();
  window.location.href = "auth.html";
});

document.getElementById("profile-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const res = await apiRequest("PUT", "/profile/me", {
      full_name: document.getElementById("prof-name").value.trim(),
      bio: document.getElementById("prof-bio").value.trim(),
      languages: document.getElementById("prof-languages").value.trim(),
      preferred_mode: document.getElementById("prof-mode").value,
    });
    setAuthSession(getToken(), res.student);
    document.getElementById("nav-student-name").textContent = res.student.full_name;
    showAlert("Profile saved.");
  } catch (err) {
    showAlert(err.message, "danger");
  }
});

document.getElementById("add-teach-btn").addEventListener("click", () => {
  const skillId = Number(document.getElementById("skill-select").value);
  const level = document.getElementById("skill-level").value;
  const skillObj = allSkills.find((s) => s.skill_id === skillId);
  if (!skillObj) return;

  const existing = teachSkills.find((s) => s.skill_id === skillId);
  if (existing) {
    existing.proficiency = level;
  } else {
    teachSkills.push({ skill_id: skillId, skill_name: skillObj.name, proficiency: level });
  }
  renderLists();
});

document.getElementById("add-learn-btn").addEventListener("click", () => {
  const skillId = Number(document.getElementById("skill-select").value);
  const level = document.getElementById("skill-level").value;
  const skillObj = allSkills.find((s) => s.skill_id === skillId);
  if (!skillObj) return;

  const existing = learnInterests.find((s) => s.skill_id === skillId);
  if (existing) {
    existing.target_level = level;
  } else {
    learnInterests.push({ skill_id: skillId, skill_name: skillObj.name, target_level: level, goal: "" });
  }
  renderLists();
});

document.getElementById("add-avail-btn").addEventListener("click", () => {
  const day_of_week = document.getElementById("avail-day").value;
  const start_time = document.getElementById("avail-start").value;
  const end_time = document.getElementById("avail-end").value;
  if (!start_time || !end_time || start_time >= end_time) {
    return showAlert("Start time must be earlier than end time.", "danger");
  }
  availability.push({ day_of_week, start_time, end_time, timezone: "Asia/Kolkata" });
  renderLists();
});

document.addEventListener("click", (e) => {
  if (e.target.dataset.removeTeach !== undefined) {
    teachSkills.splice(Number(e.target.dataset.removeTeach), 1);
    renderLists();
  } else if (e.target.dataset.removeLearn !== undefined) {
    learnInterests.splice(Number(e.target.dataset.removeLearn), 1);
    renderLists();
  } else if (e.target.dataset.removeAvail !== undefined) {
    availability.splice(Number(e.target.dataset.removeAvail), 1);
    renderLists();
  }
});

document.getElementById("save-skills-btn").addEventListener("click", async () => {
  try {
    await apiRequest("PUT", "/profile/skills", {
      teach_skills: teachSkills,
      learn_interests: learnInterests,
    });
    showAlert("Skills updated in database.");
  } catch (err) {
    showAlert(err.message, "danger");
  }
});

document.getElementById("save-avail-btn").addEventListener("click", async () => {
  try {
    await apiRequest("PUT", "/profile/availability", { availability });
    showAlert("Availability updated in database.");
  } catch (err) {
    showAlert(err.message, "danger");
  }
});

document.addEventListener("DOMContentLoaded", initProfile);
