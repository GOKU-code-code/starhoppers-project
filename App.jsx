import { useState, useEffect, useRef, useCallback } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
  LineChart, Line, CartesianGrid, Legend,
} from "recharts";
import { uploadVideo, fetchSessions, fetchSession, fetchStatus, deleteSession, videoUrl } from "./api";

/* ── Design tokens ─────────────────────────────────────────────────────────── */
const C = {
  car:        "#3498db",
  motorcycle: "#e74c3c",
  bus:        "#2ecc71",
  truck:      "#9b59b6",
};
const PALETTE = ["#3498db", "#e74c3c", "#2ecc71", "#9b59b6", "#f39c12"];

/* ── Tiny shared components ────────────────────────────────────────────────── */
function StatCard({ label, value, unit = "" }) {
  return (
    <div style={styles.statCard}>
      <div style={styles.statLabel}>{label}</div>
      <div style={styles.statValue}>{value}<span style={{ fontSize: 14, fontWeight: 400, marginLeft: 3 }}>{unit}</span></div>
    </div>
  );
}

function Badge({ status }) {
  const colors = {
    processing: { bg: "#fff8e1", text: "#f39c12" },
    completed:  { bg: "#e8f8f0", text: "#27ae60" },
    failed:     { bg: "#fde8e8", text: "#e74c3c" },
  };
  const c = colors[status] || colors.processing;
  return (
    <span style={{ fontSize: 12, padding: "3px 10px", borderRadius: 20, background: c.bg, color: c.text, fontWeight: 500 }}>
      {status}
    </span>
  );
}

function Spinner() {
  return (
    <div style={{ display: "flex", gap: 6, justifyContent: "center", padding: 16 }}>
      {[0, 1, 2].map(i => (
        <div key={i} style={{
          width: 9, height: 9, borderRadius: "50%", background: "#3498db",
          animation: `pulse 1.2s ${i * 0.2}s infinite ease-in-out`,
        }} />
      ))}
    </div>
  );
}

/* ── Upload page ───────────────────────────────────────────────────────────── */
function UploadPage({ onUploaded }) {
  const [dragging, setDragging]   = useState(false);
  const [file, setFile]           = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError]         = useState("");
  const inputRef = useRef();

  const handleFile = (f) => {
    if (!f) return;
    const allowed = ["video/mp4", "video/avi", "video/quicktime", "video/x-matroska", "video/x-msvideo"];
    if (!f.type.startsWith("video/")) {
      setError("Please upload a video file (MP4, AVI, MOV, MKV).");
      return;
    }
    setError("");
    setFile(f);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    handleFile(e.dataTransfer.files[0]);
  };

  const handleSubmit = async () => {
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      const data = await uploadVideo(file);
      onUploaded(data.session_id, data.filename);
    } catch (e) {
      setError(e.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div style={{ maxWidth: 560, margin: "0 auto", paddingTop: 40 }}>
      <div style={styles.pageTitle}>Upload traffic video</div>
      <div style={styles.pageSubtitle}>
        YOLOv8 will detect vehicles, assign IDs, draw bounding boxes &amp; movement trails,
        and save every detection to the database.
      </div>

      <div
        style={{
          ...styles.dropZone,
          borderColor: dragging ? "#3498db" : file ? "#2ecc71" : "#ccc",
          background: dragging ? "#eaf4fd" : "#fff",
        }}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
      >
        <input
          type="file"
          accept="video/*"
          ref={inputRef}
          style={{ display: "none" }}
          onChange={(e) => handleFile(e.target.files[0])}
        />
        <div style={{ fontSize: 44, marginBottom: 12 }}>🎥</div>
        {file ? (
          <>
            <div style={{ fontWeight: 500, fontSize: 16 }}>{file.name}</div>
            <div style={{ color: "#888", fontSize: 13, marginTop: 4 }}>
              {(file.size / 1024 / 1024).toFixed(1)} MB — click to change
            </div>
          </>
        ) : (
          <>
            <div style={{ fontWeight: 500, fontSize: 16 }}>Drop video here or click to browse</div>
            <div style={{ color: "#aaa", fontSize: 13, marginTop: 6 }}>MP4 · AVI · MOV · MKV</div>
          </>
        )}
      </div>

      {error && <div style={styles.errorBox}>{error}</div>}

      <button
        style={{ ...styles.btn, background: uploading || !file ? "#aaa" : "#185FA5", marginTop: 16, width: "100%" }}
        disabled={uploading || !file}
        onClick={handleSubmit}
      >
        {uploading ? "Uploading…" : "Start analysis"}
      </button>
    </div>
  );
}

/* ── Processing / Results page ─────────────────────────────────────────────── */
function ResultsPage({ sessionId }) {
  const [status, setStatus]       = useState(null);
  const [sessionData, setData]    = useState(null);
  const [loading, setLoading]     = useState(true);
  const pollRef = useRef(null);

  const poll = useCallback(async () => {
    try {
      const s = await fetchStatus(sessionId);
      setStatus(s);
      if (s.video_ready) {
        clearInterval(pollRef.current);
        const data = await fetchSession(sessionId);
        setData(data);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    poll();
    pollRef.current = setInterval(poll, 3000);
    return () => clearInterval(pollRef.current);
  }, [poll]);

  if (loading) return <Spinner />;

  if (!status?.video_ready) {
    return (
      <div style={{ textAlign: "center", paddingTop: 60 }}>
        <div style={{ fontSize: 17, fontWeight: 500 }}>Processing your video…</div>
        <div style={{ color: "#888", fontSize: 13, marginTop: 6 }}>Session: {sessionId}</div>
        <div style={{ color: "#aaa", fontSize: 12, marginTop: 4 }}>
          {status?.detections_stored ?? 0} detections stored so far
        </div>
        <Spinner />
        <div style={{ color: "#aaa", fontSize: 12, marginTop: 8 }}>Checking every 3 seconds…</div>
      </div>
    );
  }

  if (!sessionData) return <div style={{ color: "#aaa", padding: 40 }}>Loading results…</div>;

  const breakdownData = Object.entries(sessionData.vehicle_breakdown).map(([name, value]) => ({ name, value }));

  const frameGroups = {};
  sessionData.detections.forEach(d => {
    const bucket = Math.floor(d.frame / 30) * 30;
    frameGroups[bucket] = (frameGroups[bucket] || 0) + 1;
  });
  const timelineData = Object.entries(frameGroups)
    .sort(([a], [b]) => +a - +b)
    .map(([frame, count]) => ({ frame: `f${frame}`, count }));

  return (
    <div>
      <div style={styles.pageTitle}>Analysis results</div>
      <div style={{ color: "#888", fontSize: 13, marginBottom: 20 }}>
        {sessionData.filename} — {sessionData.completed_at?.slice(0, 19).replace("T", " ")}
      </div>

      {/* Stat cards */}
      <div style={{ display: "flex", gap: 12, marginBottom: 20, flexWrap: "wrap" }}>
        <StatCard label="Total detections" value={sessionData.total_detections.toLocaleString()} />
        <StatCard label="Unique vehicles" value={sessionData.unique_vehicles} />
        <StatCard label="Avg confidence" value={(sessionData.avg_confidence * 100).toFixed(1)} unit="%" />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginBottom: 20 }}>

        {/* Vehicle breakdown bar chart */}
        <div style={styles.card}>
          <div style={styles.cardTitle}>Vehicle breakdown</div>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={breakdownData} margin={{ top: 8, right: 8, bottom: 8, left: 0 }}>
              <XAxis dataKey="name" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                {breakdownData.map((entry, i) => (
                  <Cell key={i} fill={C[entry.name] || PALETTE[i % PALETTE.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Detections over time */}
        <div style={styles.card}>
          <div style={styles.cardTitle}>Detections over time (per 30 frames)</div>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={timelineData} margin={{ top: 8, right: 8, bottom: 8, left: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="frame" tick={{ fontSize: 10 }} interval="preserveStartEnd" />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Line type="monotone" dataKey="count" stroke="#3498db" dot={false} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Annotated video */}
      <div style={{ ...styles.card, marginBottom: 20 }}>
        <div style={styles.cardTitle}>Annotated output video</div>
        <video
          controls
          style={{ width: "100%", borderRadius: 8, marginTop: 8, background: "#000" }}
          src={videoUrl(sessionId)}
        />
      </div>

      {/* Detection table */}
      <div style={styles.card}>
        <div style={styles.cardTitle}>Detection log (first 500 entries)</div>
        <div style={{ overflowX: "auto", marginTop: 10 }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid #eee" }}>
                {["Frame", "Vehicle ID", "Type", "Confidence", "Bounding box (x1, y1, x2, y2)", "Timestamp"].map(h => (
                  <th key={h} style={{ padding: "7px 10px", textAlign: "left", color: "#888", fontWeight: 500 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sessionData.detections.map((d, i) => (
                <tr key={i} style={{ borderBottom: "1px solid #f5f5f5" }}>
                  <td style={styles.td}>{d.frame}</td>
                  <td style={{ ...styles.td, fontFamily: "monospace", color: C[d.vehicle_type] || "#333", fontWeight: 500 }}>{d.vehicle_id}</td>
                  <td style={{ ...styles.td, textTransform: "capitalize" }}>{d.vehicle_type}</td>
                  <td style={styles.td}>{(d.confidence * 100).toFixed(1)}%</td>
                  <td style={{ ...styles.td, fontFamily: "monospace", fontSize: 11 }}>
                    {d.bbox.map(v => Math.round(v)).join(", ")}
                  </td>
                  <td style={{ ...styles.td, color: "#aaa" }}>{d.timestamp?.slice(11, 19)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

/* ── History page ──────────────────────────────────────────────────────────── */
function HistoryPage({ onSelect }) {
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading]   = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      setSessions(await fetchSessions());
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (e, sid) => {
    e.stopPropagation();
    if (!confirm("Delete this session and all its data?")) return;
    await deleteSession(sid);
    load();
  };

  useEffect(() => { load(); }, []);

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
        <div style={styles.pageTitle}>Session history</div>
        <button style={{ ...styles.btn, background: "#555", fontSize: 13 }} onClick={load}>Refresh</button>
      </div>

      {loading && <Spinner />}
      {!loading && sessions.length === 0 && (
        <div style={{ color: "#aaa", textAlign: "center", padding: 40 }}>No sessions yet — upload a video to get started.</div>
      )}

      {sessions.map(s => (
        <div
          key={s.session_id}
          style={styles.sessionRow}
          onClick={() => onSelect(s.session_id)}
        >
          <div style={{ flex: 1 }}>
            <div style={{ fontWeight: 500, fontSize: 14 }}>{s.filename}</div>
            <div style={{ fontSize: 12, color: "#aaa", marginTop: 3, fontFamily: "monospace" }}>{s.session_id}</div>
            <div style={{ fontSize: 12, color: "#aaa", marginTop: 2 }}>
              Created: {s.created_at?.slice(0, 19).replace("T", " ")}
              {s.completed_at && (
                <span> · Completed: {s.completed_at.slice(11, 19)}</span>
              )}
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <Badge status={s.status} />
            <button
              style={{ ...styles.btn, background: "#e74c3c", padding: "5px 12px", fontSize: 12 }}
              onClick={(e) => handleDelete(e, s.session_id)}
            >
              Delete
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

/* ── Root App ──────────────────────────────────────────────────────────────── */
export default function App() {
  const [page, setPage]         = useState("upload");
  const [sessionId, setSession] = useState(null);

  const handleUploaded = (sid) => {
    setSession(sid);
    setPage("results");
  };

  const handleSelectSession = (sid) => {
    setSession(sid);
    setPage("results");
  };

  const nav = (p) => ({
    ...styles.navBtn,
    background: page === p ? "#185FA5" : "transparent",
    color:      page === p ? "#fff"     : "#555",
    fontWeight: page === p ? 500        : 400,
  });

  return (
    <div style={{ minHeight: "100vh", background: "#f7f8fa" }}>
      {/* ── Nav bar ── */}
      <header style={styles.header}>
        <div style={styles.headerInner}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span style={{ fontSize: 20, fontWeight: 600, letterSpacing: -0.5 }}>StarHopers</span>
            <span style={{ fontSize: 12, color: "#888", borderLeft: "1px solid #ddd", paddingLeft: 12 }}>
              Traffic Intelligence
            </span>
          </div>
          <nav style={{ display: "flex", gap: 6 }}>
            <button style={nav("upload")}  onClick={() => setPage("upload")}>Upload</button>
            <button style={nav("results")} onClick={() => setPage("results")} disabled={!sessionId}>
              Results
            </button>
            <button style={nav("history")} onClick={() => setPage("history")}>History</button>
          </nav>
        </div>
      </header>

      {/* ── Page content ── */}
      <main style={styles.main}>
        {page === "upload"  && <UploadPage onUploaded={handleUploaded} />}
        {page === "results" && sessionId && <ResultsPage sessionId={sessionId} />}
        {page === "results" && !sessionId && (
          <div style={{ color: "#aaa", textAlign: "center", paddingTop: 60 }}>
            No session selected — upload a video or pick one from History.
          </div>
        )}
        {page === "history" && <HistoryPage onSelect={handleSelectSession} />}
      </main>

      <style>{`
        @keyframes pulse { 0%,100%{opacity:.25;transform:scale(.9)} 50%{opacity:1;transform:scale(1)} }
        button:disabled { cursor: not-allowed; }
      `}</style>
    </div>
  );
}

/* ── Styles ────────────────────────────────────────────────────────────────── */
const styles = {
  header: {
    background: "#fff",
    borderBottom: "1px solid #eee",
    position: "sticky",
    top: 0,
    zIndex: 10,
  },
  headerInner: {
    maxWidth: 1100,
    margin: "0 auto",
    padding: "0 24px",
    height: 56,
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
  },
  main: {
    maxWidth: 1100,
    margin: "0 auto",
    padding: "32px 24px 60px",
  },
  navBtn: {
    padding: "7px 16px",
    borderRadius: 8,
    border: "none",
    cursor: "pointer",
    fontSize: 14,
    transition: "background 0.15s",
  },
  pageTitle: {
    fontSize: 22,
    fontWeight: 600,
    marginBottom: 6,
  },
  pageSubtitle: {
    fontSize: 14,
    color: "#888",
    lineHeight: 1.6,
    marginBottom: 28,
  },
  card: {
    background: "#fff",
    borderRadius: 12,
    border: "1px solid #eee",
    padding: "16px 20px",
  },
  cardTitle: {
    fontSize: 13,
    fontWeight: 500,
    color: "#555",
    marginBottom: 4,
  },
  statCard: {
    background: "#fff",
    border: "1px solid #eee",
    borderRadius: 10,
    padding: "14px 18px",
    flex: 1,
    minWidth: 120,
  },
  statLabel: {
    fontSize: 12,
    color: "#aaa",
    marginBottom: 4,
  },
  statValue: {
    fontSize: 28,
    fontWeight: 600,
    color: "#1a1a2e",
  },
  td: {
    padding: "6px 10px",
    color: "#333",
  },
  btn: {
    padding: "9px 20px",
    borderRadius: 8,
    border: "none",
    color: "#fff",
    cursor: "pointer",
    fontSize: 14,
    fontWeight: 500,
  },
  dropZone: {
    border: "2px dashed #ccc",
    borderRadius: 14,
    padding: "48px 24px",
    textAlign: "center",
    cursor: "pointer",
    transition: "border-color 0.2s, background 0.2s",
  },
  sessionRow: {
    background: "#fff",
    border: "1px solid #eee",
    borderRadius: 10,
    padding: "14px 16px",
    marginBottom: 10,
    cursor: "pointer",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    transition: "border-color 0.15s",
  },
  errorBox: {
    background: "#fde8e8",
    color: "#c0392b",
    borderRadius: 8,
    padding: "10px 14px",
    fontSize: 13,
    marginTop: 10,
  },
};
