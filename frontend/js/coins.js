import { apiRequest, getToken } from "./api.js";

if (!getToken()) {
  window.location.href = "auth.html";
}

function showAlert(message, type = "danger") {
  const box = document.getElementById("coins-alert");
  box.textContent = message;
  box.className = `alert alert-${type}`;
}

async function loadLedger() {
  try {
    const data = await apiRequest("GET", "/coins/ledger");
    document.getElementById("coin-balance").textContent = `${data.balance} SC`;
    document.getElementById("coin-earned").textContent = `+${data.summary.earn || 0} SC`;
    document.getElementById("coin-spent").textContent = `-${data.summary.spend || 0} SC`;

    const tbody = document.getElementById("ledger-tbody");
    tbody.innerHTML = data.transactions
      .map((tx) => {
        const sign = tx.amount >= 0 ? `+${tx.amount}` : `${tx.amount}`;
        const cls = tx.amount >= 0 ? "text-success" : "text-danger";
        const dateStr = tx.created_at ? new Date(tx.created_at).toLocaleString() : "";
        return `
        <tr>
          <td><span class="badge text-bg-secondary">${tx.transaction_type}</span></td>
          <td>${tx.description || ""}</td>
          <td class="text-end fw-semibold ${cls}">${sign}</td>
          <td class="text-end">${tx.balance_after}</td>
          <td class="small text-muted">${dateStr}</td>
        </tr>`;
      })
      .join("");
  } catch (err) {
    showAlert(err.message);
  }
}

document.addEventListener("DOMContentLoaded", loadLedger);
