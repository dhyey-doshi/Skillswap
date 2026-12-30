/**
 * Fetch API wrapper for SkillSwap backend communication.
 */

const API_BASE = "http://localhost:5000/api";

export async function apiGet(path) {
  const response = await fetch(`${API_BASE}${path}`);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}
