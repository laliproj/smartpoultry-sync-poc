import { useState, useEffect, useCallback, useRef } from "react";
import { db, generateUUID, getOrCreateDeviceId, regenerateDeviceId } from "./db.js";

const API_BASE = "http://127.0.0.1:8000/api";

// ─── Inline styles (zero external dependencies) ───────────────────────────────
const S = {
  page: { fontFamily: "monospace", maxWidth: 1400, margin: "0 auto", padding: 16 },
  row: { display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" },
  col2: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginTop: 16 },
  card: { border: "1px solid #ccc", borderRadius: 6, padding: 12 },
  h2: { margin: "0 0 10px", fontSize: 15 },
  badge: (color) => ({
    display: "inline-block", background: color, color: "#fff",
    borderRadius: 4, padding: "2px 7px", fontSize: 12, marginLeft: 4,
  }),
  tbl: { width: "100%", borderCollapse: "collapse", fontSize: 12, marginTop: 8 },
  th: { background: "#f0f0f0", padding: "4px 8px", border: "1px solid #ddd", textAlign: "left" },
  td: { padding: "4px 8px", border: "1px solid #ddd", verticalAlign: "top", wordBreak: "break-all" },
  btn: (color = "#333") => ({
    cursor: "pointer", padding: "5px 10px", background: color,
    color: "#fff", border: "none", borderRadius: 4, fontSize: 12, marginLeft: 4,
  }),
  input: { padding: "5px 8px", border: "1px solid #aaa", borderRadius: 4, fontSize: 13 },
  warn: { background: "#fff3cd", border: "1px solid #ffc107", borderRadius: 4, padding: 8, fontSize: 12, marginTop: 8 },
  ok:   { background: "#d4edda", border: "1px solid #28a745", borderRadius: 4, padding: 8, fontSize: 12, marginTop: 8 },
};

// ─── Tiny log ring (last 50 messages) ────────────────────────────────────────
let _logs = [];
function pushLog(msg) {
  _logs = [{ t: new Date().toLocaleTimeString(), msg }, ..._logs.slice(0, 49)];
}

export default function App() {
  // ── Identity state ──────────────────────────────────────────────────────────
  const [deviceId, setDeviceId] = useState(() => getOrCreateDeviceId());
  const [userId, setUserId] = useState("user_A");

  // ── Network / test controls ─────────────────────────────────────────────────
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const [simulateDrop, setSimulateDrop] = useState(false);  // fail next sync call
  const [wrongClock, setWrongClock] = useState(false);       // set client_created_at to 1999

  // ── Form ────────────────────────────────────────────────────────────────────
  const [eggs, setEggs] = useState(0);
  const [notes, setNotes] = useState("");

  // ── Data ────────────────────────────────────────────────────────────────────
  const [localRecords, setLocalRecords] = useState([]);
  const [serverRecords, setServerRecords] = useState([]);
  const [syncing, setSyncing] = useState(false);
  const [logs, setLogs] = useState([]);

  const simulateDropRef = useRef(simulateDrop);
  useEffect(() => { simulateDropRef.current = simulateDrop; }, [simulateDrop]);

  const triggerSyncRef = useRef(null);

  // ─── Logging helper ─────────────────────────────────────────────────────────
  const log = useCallback((msg) => {
    pushLog(msg);
    setLogs([..._logs]);
  }, []);

  // ─── Load local outbox ──────────────────────────────────────────────────────
  const refreshLocal = useCallback(async () => {
    const all = await db.outbox.orderBy("id").reverse().toArray();
    setLocalRecords(all);
  }, []);

  // ─── Load server records ────────────────────────────────────────────────────
  const refreshServer = useCallback(async () => {
    try {
      const r = await fetch(`${API_BASE}/records/`);
      const data = await r.json();
      setServerRecords(data);
    } catch {
      log("⚠️  Could not reach server for GET /api/records/");
    }
  }, [log]);

  // ─── Initial load + online/offline listeners ─────────────────────────────────
  useEffect(() => {
    refreshLocal();
    refreshServer();

    const goOnline = () => {
      setIsOnline(true);
      log("🌐 Browser went online – triggering auto-sync…");
      triggerSyncRef.current?.();   // auto-sync on reconnect
    };
    const goOffline = () => {
      setIsOnline(false);
      log("📴 Browser went offline");
    };

    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ─── Core sync engine ────────────────────────────────────────────────────────
  const triggerSync = useCallback(async () => {
    if (syncing) return;
    setSyncing(true);
    log("🔄 Sync started…");

    try {
      // Only sync records belonging to the ACTIVE user (isolation rule).
      const pending = await db.outbox
        .where("status").equals("pending")
        .and((r) => r.user_id === userId)
        .toArray();

      if (pending.length === 0) {
        log("✅ Nothing to sync for " + userId);
        setSyncing(false);
        return;
      }

      log(`📦 Sending ${pending.length} record(s) for ${userId}…`);

      // ── Simulate connection drop ─────────────────────────────────────────────
      if (simulateDropRef.current) {
        setSimulateDrop(false);   // one-shot
        throw new Error("SIMULATED_DROP – connection dropped mid-sync");
      }

      const payload = pending.map((r) => ({
        operation_id: r.operation_id,
        user_id: r.user_id,
        device_id: r.device_id,
        payload: r.payload,
        client_created_at: r.client_created_at,
      }));

      const res = await fetch(`${API_BASE}/sync/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const json = await res.json();
      const results = json.results;

      // Mark each record synced/duplicated in IndexedDB
      for (let i = 0; i < results.length; i++) {
        const result = results[i];
        const local = pending[i];
        if (result.status === "created" || result.status === "duplicate_ignored") {
          await db.outbox.update(local.id, {
            status: "synced",
            server_received_at: result.server_received_at,
          });
          log(
            result.status === "created"
              ? `✅ Synced: ${local.operation_id.slice(0, 8)}…`
              : `♻️  Duplicate ignored: ${local.operation_id.slice(0, 8)}…`
          );
        } else {
          log(`❌ Error for ${local.operation_id.slice(0, 8)}: ${JSON.stringify(result.detail)}`);
        }
      }
    } catch (err) {
      log("❌ Sync failed: " + err.message + " — records remain pending for retry.");
    }

    setSyncing(false);
    await refreshLocal();
    await refreshServer();
  }, [syncing, userId, log, refreshLocal, refreshServer]);

  useEffect(() => { triggerSyncRef.current = triggerSync; }, [triggerSync]);

  // ─── Create a new record ─────────────────────────────────────────────────────
  const handleCreate = async () => {
    const opId = generateUUID();

    // Wrong-clock toggle: send year 1999 or 2099 to prove server ignores it.
    const clientTs = wrongClock
      ? wrongClock === "past"
        ? "1999-01-01T00:00:00.000Z"
        : "2099-12-31T23:59:59.999Z"
      : new Date().toISOString();

    const record = {
      operation_id: opId,
      user_id: userId,
      device_id: deviceId,
      payload: { eggs_collected: Number(eggs), notes },
      client_created_at: clientTs,
      status: "pending",
      // Will be filled in after successful sync
      server_received_at: null,
    };

    await db.outbox.add(record);
    log(`📝 Created record ${opId.slice(0, 8)}… (${userId}, clock=${wrongClock ? "WRONG-" + wrongClock : "correct"})`);
    setEggs(0);
    setNotes("");
    await refreshLocal();
  };

  // ─── Re-send same operation_id (idempotency test) ───────────────────────────
  const handleResend = async (record) => {
    log(`🧪 Re-sending operation_id ${record.operation_id.slice(0, 8)}… to test idempotency…`);
    try {
      const res = await fetch(`${API_BASE}/sync/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          operation_id: record.operation_id,
          user_id: record.user_id,
          device_id: record.device_id,
          payload: record.payload,
          client_created_at: record.client_created_at,
        }),
      });
      const json = await res.json();
      const r = json.results[0];
      log(
        r.status === "duplicate_ignored"
          ? `✅ Idempotency PASS: server returned duplicate_ignored, server_received_at=${r.server_received_at}`
          : `⚠️  Unexpected status: ${r.status}`
      );
    } catch (err) {
      log("❌ Resend failed: " + err.message);
    }
    await refreshServer();
  };

  // ─── Regenerate device ───────────────────────────────────────────────────────
  const handleNewDevice = () => {
    const id = regenerateDeviceId();
    setDeviceId(id);
    log(`🔁 New device_id generated: ${id}`);
  };

  // ─── Derived counts ──────────────────────────────────────────────────────────
  const myPending   = localRecords.filter((r) => r.user_id === userId && r.status === "pending");
  const otherPending = localRecords.filter((r) => r.user_id !== userId && r.status === "pending");
  const myRecords   = localRecords.filter((r) => r.user_id === userId);

  return (
    <div style={S.page}>
      <h1 style={{ margin: "0 0 4px" }}>🐔 SmartPoultry – Offline-First Sync PoC</h1>
      <p style={{ margin: "0 0 12px", fontSize: 12, color: "#555" }}>
        Technical feasibility test harness · Django REST Framework + Dexie.js (IndexedDB)
      </p>

      {/* ── Identity Bar ─────────────────────────────────────────────────── */}
      <div style={{ ...S.card, marginBottom: 12 }}>
        <div style={S.row}>
          <strong>User:</strong>
          <select
            style={S.input}
            value={userId}
            onChange={(e) => setUserId(e.target.value)}
          >
            <option value="user_A">user_A</option>
            <option value="user_B">user_B</option>
            <option value="user_C">user_C</option>
          </select>

          <strong style={{ marginLeft: 12 }}>Device ID:</strong>
          <code style={{ fontSize: 11 }}>{deviceId}</code>
          <button style={S.btn("#555")} onClick={handleNewDevice}>
            🔁 New Device
          </button>

          <strong style={{ marginLeft: 12 }}>Network:</strong>
          <span style={S.badge(isOnline ? "#28a745" : "#dc3545")}>
            {isOnline ? "ONLINE" : "OFFLINE"}
          </span>
        </div>
      </div>

      {/* ── Test Controls ────────────────────────────────────────────────── */}
      <div style={{ ...S.card, marginBottom: 12 }}>
        <strong>⚙️ Test Controls</strong>
        <div style={{ ...S.row, marginTop: 8, flexWrap: "wrap", gap: 16 }}>

          <label style={{ display: "flex", alignItems: "center", gap: 6, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={simulateDrop}
              onChange={(e) => {
                setSimulateDrop(e.target.checked);
                log(e.target.checked
                  ? "⚡ Simulate Drop ON – next sync attempt will fail mid-flight"
                  : "⚡ Simulate Drop OFF");
              }}
            />
            Simulate Connection Drop (fail next sync)
          </label>

          <label style={{ display: "flex", alignItems: "center", gap: 6, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={wrongClock === "past"}
              onChange={(e) => {
                setWrongClock(e.target.checked ? "past" : false);
                log(e.target.checked ? "🕐 Wrong Clock → 1999" : "🕐 Wrong Clock OFF");
              }}
            />
            Wrong Clock → 1999 (past)
          </label>

          <label style={{ display: "flex", alignItems: "center", gap: 6, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={wrongClock === "future"}
              onChange={(e) => {
                setWrongClock(e.target.checked ? "future" : false);
                log(e.target.checked ? "🕐 Wrong Clock → 2099" : "🕐 Wrong Clock OFF");
              }}
            />
            Wrong Clock → 2099 (future)
          </label>
        </div>
      </div>

      {/* ── Create Record Form ────────────────────────────────────────────── */}
      <div style={{ ...S.card, marginBottom: 12 }}>
        <strong>📝 New Record</strong>
        <div style={{ ...S.row, marginTop: 8 }}>
          <label>Eggs collected:</label>
          <input
            style={{ ...S.input, width: 80 }}
            type="number"
            min={0}
            value={eggs}
            onChange={(e) => setEggs(e.target.value)}
          />
          <label>Notes:</label>
          <input
            style={{ ...S.input, width: 240 }}
            type="text"
            value={notes}
            placeholder="e.g. Morning batch"
            onChange={(e) => setNotes(e.target.value)}
          />
          <button style={S.btn("#007bff")} onClick={handleCreate}>
            ➕ Add to Outbox
          </button>
          {wrongClock && (
            <span style={S.badge("#e83e8c")}>
              ⚠️ client_created_at = {wrongClock === "past" ? "1999" : "2099"}
            </span>
          )}
        </div>
      </div>

      {/* ── Sync Bar ─────────────────────────────────────────────────────── */}
      <div style={{ ...S.card, marginBottom: 12 }}>
        <div style={S.row}>
          <button
            style={S.btn(syncing ? "#888" : "#28a745")}
            onClick={triggerSync}
            disabled={syncing}
          >
            {syncing ? "⏳ Syncing…" : "🔄 Sync Pending Queue Now"}
          </button>
          <span style={{ fontSize: 12 }}>
            Pending (mine):
            <span style={S.badge(myPending.length > 0 ? "#dc3545" : "#28a745")}>
              {myPending.length}
            </span>
          </span>
          {otherPending.length > 0 && (
            <span style={{ fontSize: 12 }}>
              🔒 Locked (other users):
              <span style={S.badge("#6c757d")}>{otherPending.length}</span>
            </span>
          )}
        </div>
        {otherPending.length > 0 && (
          <div style={S.warn}>
            🔒 <strong>{otherPending.length}</strong> pending record(s) from other user(s) on this
            device are safely isolated in IndexedDB and will NOT be synced under your session.
            Switch to that user to sync their queue.
          </div>
        )}
      </div>

      {/* ── Side-by-side tables ───────────────────────────────────────────── */}
      <div style={S.col2}>

        {/* LEFT: Local Outbox */}
        <div style={S.card}>
          <h2 style={S.h2}>
            📱 Local IndexedDB Outbox
            <span style={S.badge("#6c757d")}>{myRecords.length} mine</span>
            {otherPending.length > 0 && (
              <span style={S.badge("#888")}>+{otherPending.length} locked</span>
            )}
          </h2>
          <table style={S.tbl}>
            <thead>
              <tr>
                <th style={S.th}>op_id (8ch)</th>
                <th style={S.th}>user</th>
                <th style={S.th}>device (8ch)</th>
                <th style={S.th}>eggs</th>
                <th style={S.th}>client_created_at</th>
                <th style={S.th}>status</th>
                <th style={S.th}>actions</th>
              </tr>
            </thead>
            <tbody>
              {localRecords.length === 0 && (
                <tr>
                  <td colSpan={7} style={{ ...S.td, textAlign: "center", color: "#888" }}>
                    No records yet
                  </td>
                </tr>
              )}
              {localRecords.map((r) => {
                const isMine = r.user_id === userId;
                const isOther = !isMine && r.status === "pending";
                return (
                  <tr
                    key={r.id}
                    style={{
                      background: isOther ? "#f8f9fa" : "transparent",
                      opacity: isOther ? 0.6 : 1,
                    }}
                  >
                    <td style={S.td}>{r.operation_id.slice(0, 8)}…</td>
                    <td style={S.td}>
                      {r.user_id}
                      {isOther && (
                        <span style={S.badge("#6c757d")} title="Locked – belongs to another user">
                          🔒
                        </span>
                      )}
                    </td>
                    <td style={S.td}>{r.device_id.slice(0, 8)}…</td>
                    <td style={S.td}>{r.payload?.eggs_collected ?? "—"}</td>
                    <td style={S.td} title={r.client_created_at}>
                      <span style={
                        r.client_created_at?.startsWith("1999") || r.client_created_at?.startsWith("2099")
                          ? { color: "#e83e8c", fontWeight: "bold" }
                          : {}
                      }>
                        {r.client_created_at ? r.client_created_at.slice(0, 19) : "—"}
                      </span>
                    </td>
                    <td style={S.td}>
                      <span style={S.badge(r.status === "synced" ? "#28a745" : "#dc3545")}>
                        {r.status}
                      </span>
                    </td>
                    <td style={S.td}>
                      <button
                        style={S.btn("#fd7e14")}
                        title="Re-send same operation_id to test idempotency"
                        onClick={() => handleResend(r)}
                      >
                        ♻️ Resend
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* RIGHT: Server Records */}
        <div style={S.card}>
          <h2 style={S.h2}>
            🖥️ Server DB (authoritative)
            <button
              style={{ ...S.btn("#555"), marginLeft: 8, fontSize: 11 }}
              onClick={refreshServer}
            >
              ↻ Refresh
            </button>
          </h2>
          <table style={S.tbl}>
            <thead>
              <tr>
                <th style={S.th}>op_id (8ch)</th>
                <th style={S.th}>user</th>
                <th style={S.th}>eggs</th>
                <th style={S.th}>client_created_at ⚠️</th>
                <th style={S.th}>server_received_at ✅</th>
              </tr>
            </thead>
            <tbody>
              {serverRecords.length === 0 && (
                <tr>
                  <td colSpan={5} style={{ ...S.td, textAlign: "center", color: "#888" }}>
                    No server records yet
                  </td>
                </tr>
              )}
              {serverRecords.map((r) => {
                const clockMismatch =
                  r.client_created_at?.startsWith("1999") ||
                  r.client_created_at?.startsWith("2099");
                return (
                  <tr key={r.operation_id}>
                    <td style={S.td}>{String(r.operation_id).slice(0, 8)}…</td>
                    <td style={S.td}>{r.user_id}</td>
                    <td style={S.td}>{r.payload?.eggs_collected ?? "—"}</td>
                    <td
                      style={S.td}
                      title={`client said: ${r.client_created_at}`}
                    >
                      <span style={clockMismatch ? { color: "#e83e8c", fontWeight: "bold" } : {}}>
                        {r.client_created_at ? r.client_created_at.slice(0, 19) : "—"}
                      </span>
                      {clockMismatch && (
                        <span style={S.badge("#e83e8c")} title="Wrong clock detected – server ignored it">
                          ⚠️ BAD CLOCK
                        </span>
                      )}
                    </td>
                    <td style={{ ...S.td, fontWeight: "bold", color: "#155724" }}>
                      {r.server_received_at ? r.server_received_at.slice(0, 19) : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* ── Activity Log ─────────────────────────────────────────────────── */}
      <div style={{ ...S.card, marginTop: 16 }}>
        <strong>📋 Activity Log</strong>
        <div
          style={{
            marginTop: 8, maxHeight: 180, overflowY: "auto",
            fontSize: 11, lineHeight: 1.6, background: "#1e1e1e",
            color: "#d4d4d4", padding: 10, borderRadius: 4,
          }}
        >
          {logs.length === 0 && <span style={{ color: "#888" }}>No activity yet…</span>}
          {logs.map((l, i) => (
            <div key={i}>
              <span style={{ color: "#888" }}>[{l.t}]</span> {l.msg}
            </div>
          ))}
        </div>
      </div>

      {/* ── Test Case Checklist ───────────────────────────────────────────── */}
      <div style={{ ...S.card, marginTop: 16, fontSize: 12 }}>
        <strong>🧪 5 Edge-Case Test Checklist</strong>
        <ol style={{ margin: "8px 0 0 16px", lineHeight: 2 }}>
          <li>
            <strong>Offline → Online sync:</strong> Add records while offline (or simulate), click
            "Sync Pending Queue Now" – all should move to <code>synced</code>.
          </li>
          <li>
            <strong>Retry after drop:</strong> Enable "Simulate Connection Drop", click Sync – log
            shows error, records stay <code>pending</code>. Disable drop, sync again – succeeds.
          </li>
          <li>
            <strong>Duplicate operation_id:</strong> Click ♻️ Resend on any synced record – log
            shows <code>duplicate_ignored</code>; server table row count stays the same.
          </li>
          <li>
            <strong>Wrong phone clock:</strong> Enable "Wrong Clock → 1999", create a record, sync.
            Server table shows <em>correct</em> <code>server_received_at</code> even though
            <code>client_created_at</code> shows 1999 (highlighted pink).
          </li>
          <li>
            <strong>Shared device / user isolation:</strong> As user_A add records. Switch to
            user_B – user_A's pending records show 🔒 locked badges, pending count says 0 for
            user_B. Sync as user_B → only user_B records are sent. Switch back to user_A and sync
            → user_A records sync cleanly.
          </li>
        </ol>
      </div>
    </div>
  );
}
