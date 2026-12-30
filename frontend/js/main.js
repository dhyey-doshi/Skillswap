import { apiGet } from "./api.js";

async function checkBackendHealth() {
  const badge = document.getElementById("api-status-badge");
  if (!badge) return;

  try {
    const data = await apiGet("/health");
    badge.textContent = `API: ${data.status} | DB: ${data.database}`;
    badge.className = "badge text-bg-success";
  } catch (err) {
    badge.textContent = "API offline";
    badge.className = "badge text-bg-danger";
  }
}

document.addEventListener("DOMContentLoaded", checkBackendHealth);
