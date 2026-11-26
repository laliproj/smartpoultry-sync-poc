import Dexie from "dexie";

export const db = new Dexie("SmartPoultryPoC");

db.version(1).stores({
  // ++id  → auto-increment primary key
  // The rest are indexed columns for fast queries
  outbox: "++id, operation_id, user_id, device_id, status",
});

// ─── Helper: generate a v4-style UUID without crypto dependency ───────────────
export function generateUUID() {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
  });
}

// ─── Persist device_id across page reloads ────────────────────────────────────
export function getOrCreateDeviceId() {
  let id = localStorage.getItem("smartpoultry_device_id");
  if (!id) {
    id = "dev-" + generateUUID();
    localStorage.setItem("smartpoultry_device_id", id);
  }
  return id;
}

export function regenerateDeviceId() {
  const id = "dev-" + generateUUID();
  localStorage.setItem("smartpoultry_device_id", id);
  return id;
}
