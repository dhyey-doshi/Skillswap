/**
 * Fetch API wrapper and auth session helpers for SkillSwap.
 */

const API_BASE =
  window.location.hostname === "localhost" && window.location.port !== "5000"
    ? "http://localhost:5000/api"
    : "/api";
const TOKEN_KEY = "skillswap_token";
const STUDENT_KEY = "skillswap_student";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setAuthSession(token, student) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(STUDENT_KEY, JSON.stringify(student));
}

export function getCurrentStudent() {
  const raw = localStorage.getItem(STUDENT_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function clearAuthSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(STUDENT_KEY);
}

export async function apiRequest(method, path, body = null) {
  const headers = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const options = { method, headers };
  if (body !== null) {
    options.body = JSON.stringify(body);
  }

  const response = await fetch(`${API_BASE}${path}`, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

export function apiGet(path) {
  return apiRequest("GET", path);
}
