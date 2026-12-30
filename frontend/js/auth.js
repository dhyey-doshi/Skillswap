import { apiRequest, getToken, setAuthSession } from "./api.js";

const EMAIL_REGEX = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;

function showAlert(message, type = "danger") {
  const box = document.getElementById("auth-alert");
  box.textContent = message;
  box.className = `alert alert-${type}`;
}

if (getToken()) {
  window.location.href = "profile.html";
}

document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;

  if (!EMAIL_REGEX.test(email)) {
    return showAlert("Please enter a valid email address.");
  }
  if (!password) {
    return showAlert("Password is required.");
  }

  const btn = document.getElementById("login-btn");
  btn.disabled = true;
  btn.textContent = "Logging in...";
  try {
    const data = await apiRequest("POST", "/auth/login", { email, password });
    setAuthSession(data.token, data.student);
    window.location.href = "profile.html";
  } catch (err) {
    showAlert(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Login";
  }
});

document.getElementById("register-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const full_name = document.getElementById("reg-name").value.trim();
  const email = document.getElementById("reg-email").value.trim();
  const password = document.getElementById("reg-password").value;
  const languages = document.getElementById("reg-languages").value.trim();
  const preferred_mode = document.getElementById("reg-mode").value;

  if (full_name.length < 2) {
    return showAlert("Full name must be at least 2 characters.");
  }
  if (!EMAIL_REGEX.test(email)) {
    return showAlert("Please enter a valid email address.");
  }
  if (password.length < 6) {
    return showAlert("Password must be at least 6 characters long.");
  }

  const btn = document.getElementById("register-btn");
  btn.disabled = true;
  btn.textContent = "Creating account...";
  try {
    const data = await apiRequest("POST", "/auth/register", {
      full_name,
      email,
      password,
      languages,
      preferred_mode,
    });
    setAuthSession(data.token, data.student);
    window.location.href = "profile.html";
  } catch (err) {
    showAlert(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Create Account";
  }
});
