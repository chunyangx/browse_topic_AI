const databaseStatus = document.querySelector("#database-status");

async function checkDatabase() {
  try {
    const response = await fetch("/api/health", { cache: "no-store" });
    const health = await response.json();
    if (response.ok && health.postgresql === "reachable") {
      databaseStatus.textContent = "PostgreSQL is reachable.";
      return;
    }
    if (response.status === 503 && health.postgresql === "unavailable") {
      databaseStatus.textContent = "PostgreSQL is unavailable.";
      return;
    }
  } catch {
    // Network or response errors mean the check could not be completed.
  }
  databaseStatus.textContent = "Could not check PostgreSQL. Reload to try again.";
}

checkDatabase();
