import { useEffect, useState } from "react";
import {
  ShieldAlert,
  Bug,
  Sparkles,
  GitBranch,
  Code2,
  Copy,
  Check,
  Loader2,
  CheckCircle2,
  XCircle,
  History,
  Trash2,
} from "lucide-react";
import LoginPage from "./LoginPage";
import "./App.css";

const API_BASE = import.meta.env.VITE_API_URL;

function SeverityBadge({ severity }) {
  const s = (severity || "LOW").toUpperCase();
  return <span className={`badge badge-${s.toLowerCase()}`}>{s}</span>;
}

function CategoryIcon({ category }) {
  const c = (category || "").toUpperCase();
  if (c === "SECURITY") return <ShieldAlert size={16} className="icon-security" />;
  if (c === "BUG") return <Bug size={16} className="icon-bug" />;
  return <Sparkles size={16} className="icon-quality" />;
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <button className="copy-btn" onClick={handleCopy} title="Copy fix">
      {copied ? <Check size={14} /> : <Copy size={14} />}
      <span>{copied ? "Copied" : "Copy"}</span>
    </button>
  );
}

function ReportCard({ filePath, report }) {
  return (
    <div className="report-card">
      <div className="report-header">
        <div>
          <h3 className="file-title">{filePath}</h3>
          <p className="summary">{report.overall_summary}</p>
        </div>
        <div className={`status-pill ${report.approved ? "approved" : "changes"}`}>
          {report.approved ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
          <span>{report.approved ? "Approved" : "Changes Requested"}</span>
        </div>
      </div>

      <div className="issues-list">
        {report.issues.length === 0 ? (
          <p className="no-issues">No issues found! Clean code.</p>
        ) : (
          report.issues.map((issue, idx) => (
            <div key={idx} className="issue-item">
              <div className="issue-top">
                <div className="issue-meta">
                  <CategoryIcon category={issue.category} />
                  <strong>{issue.title}</strong>
                  <SeverityBadge severity={issue.severity} />
                </div>
                <div className="issue-tags">
                  <span className="tag">Line {issue.line_number}</span>
                  <span className="tag tag-agent">{issue.agent_source}</span>
                </div>
              </div>
              <p className="issue-desc">{issue.description}</p>
              {issue.suggested_fix && (
                <div className="fix-box">
                  <div className="fix-header">
                    <span>Suggested Fix</span>
                    <CopyButton text={issue.suggested_fix} />
                  </div>
                  <pre>
                    <code>{issue.suggested_fix}</code>
                  </pre>
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [myRepos, setMyRepos] = useState([]);

  const [mode, setMode] = useState("repo"); // "repo", "code", or "history"
  const [repoUrl, setRepoUrl] = useState("");
  const [maxFiles, setMaxFiles] = useState(1);
  const [filePath, setFilePath] = useState("snippet.py");
  const [codeContent, setCodeContent] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [results, setResults] = useState([]);

  const [history, setHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const urlToken = params.get("token");
    if (urlToken) {
      localStorage.setItem("session_token", urlToken);
      window.history.replaceState({}, document.title, window.location.pathname);
    }

    const token = localStorage.getItem("session_token");
    if (!token) {
      setAuthLoading(false);
      return;
    }

    Promise.all([
      fetch(`${API_BASE}/auth/me`, {
        headers: { Authorization: `Bearer ${token}` },
      }).then((r) => (r.ok ? r.json() : null)),
      fetch(`${API_BASE}/auth/my-repos`, {
        headers: { Authorization: `Bearer ${token}` },
      }).then((r) => (r.ok ? r.json() : [])),
    ])
      .then(([profile, repos]) => {
        if (profile) {
          setUser(profile);
          setMyRepos(repos || []);
        } else {
          localStorage.removeItem("session_token");
        }
      })
      .finally(() => setAuthLoading(false));
  }, []);

  const fetchHistory = async () => {
    const token = localStorage.getItem("session_token");
    if (!token) return;
    setHistoryLoading(true);
    try {
      const res = await fetch(`${API_BASE}/history`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setHistory(data);
      }
    } finally {
      setHistoryLoading(false);
    }
  };

  const handleDeleteHistory = async (id) => {
    const token = localStorage.getItem("session_token");
    if (!token) return;
    const res = await fetch(`${API_BASE}/history/${id}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) {
      setHistory((prev) => prev.filter((item) => item.id !== id));
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("session_token");
    setUser(null);
    setMyRepos([]);
    setResults([]);
    setHistory([]);
    setError("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setResults([]);
    setLoading(true);

    const token = localStorage.getItem("session_token");
    const headers = {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };

    try {
      if (mode === "repo") {
        const res = await fetch(`${API_BASE}/review-repo`, {
          method: "POST",
          headers,
          body: JSON.stringify({
            repo_url: repoUrl.trim(),
            max_files: Number(maxFiles),
            github_token: null,
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Failed to scan repository");
        setResults(data.results || []);
      } else {
        const res = await fetch(`${API_BASE}/review`, {
          method: "POST",
          headers,
          body: JSON.stringify({
            file_path: filePath.trim() || "snippet.py",
            code_content: codeContent,
            repo_context: "",
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Failed to review code");
        setResults([{ file_path: filePath.trim() || "snippet.py", report: data }]);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (authLoading) {
    return (
      <div style={{ padding: 40, textAlign: "center", color: "#cbd5e1" }}>
        Loading...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <div className="app-container">
      <header className="hero">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "12px",
            marginBottom: "16px",
          }}
        >
          <span style={{ fontSize: "13px", color: "#94a3b8" }}>
            Signed in as <strong>@{user.username}</strong>
          </span>
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <img
              src={user.avatar_url}
              alt={user.username}
              style={{ width: 32, height: 32, borderRadius: "50%" }}
            />
            <button
              type="button"
              onClick={handleLogout}
              className="copy-btn"
              style={{ cursor: "pointer" }}
            >
              Sign out
            </button>
          </div>
        </div>
        <h1>Autonomous Code Review Agent</h1>
        <p>
          Multi-agent static analysis + Bug, Security, and Quality reviews
          powered by LangGraph &amp; Groq.
        </p>
      </header>

      <div className="tabs">
        <button
          className={`tab ${mode === "repo" ? "active" : ""}`}
          onClick={() => setMode("repo")}
        >
          <GitBranch size={16} />
          Scan GitHub Repo
        </button>
        <button
          className={`tab ${mode === "code" ? "active" : ""}`}
          onClick={() => setMode("code")}
        >
          <Code2 size={16} />
          Paste Code Snippet
        </button>
        <button
          className={`tab ${mode === "history" ? "active" : ""}`}
          onClick={() => {
            setMode("history");
            fetchHistory();
          }}
        >
          <History size={16} />
          Review History
        </button>
      </div>

      {mode === "history" ? (
        <div className="results-section">
          {historyLoading ? (
            <div className="card" style={{ textAlign: "center" }}>
              <Loader2 size={18} className="spin" /> Loading history...
            </div>
          ) : history.length === 0 ? (
            <div className="card" style={{ textAlign: "center", color: "#94a3b8" }}>
              No reviews saved yet. Run a snippet or repo scan to see it here!
            </div>
          ) : (
            history.map((item) => (
              <div key={item.id} style={{ position: "relative", marginBottom: "18px" }}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    fontSize: "12px",
                    color: "#94a3b8",
                    marginBottom: "6px",
                  }}
                >
                  <span>
                    {item.source_type === "repo" ? "GitHub Repo" : "Code Snippet"} •{" "}
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                  <button
                    type="button"
                    className="copy-btn"
                    onClick={() => handleDeleteHistory(item.id)}
                    title="Delete from history"
                  >
                    <Trash2 size={14} /> Delete
                  </button>
                </div>
                <ReportCard filePath={item.target_name} report={item.report} />
              </div>
            ))
          )}
        </div>
      ) : (
        <>
          <form className="card" onSubmit={handleSubmit}>
            {mode === "repo" ? (
              <>
                {myRepos.length > 0 && (
                  <div className="field" style={{ marginBottom: "14px" }}>
                    <label>Quick Select from Your GitHub Repos</label>
                    <select
                      value={repoUrl}
                      onChange={(e) => setRepoUrl(e.target.value)}
                      style={{
                        width: "100%",
                        padding: "10px 12px",
                        borderRadius: "8px",
                        background: "#0f172a",
                        color: "#f8fafc",
                        border: "1px solid #334155",
                      }}
                    >
                      <option value="">-- Choose a repository --</option>
                      {myRepos.map((repo) => (
                        <option key={repo.full_name} value={repo.html_url}>
                          {repo.full_name} {repo.private ? "(Private)" : ""}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <div className="form-grid">
                  <div className="field flex-grow">
                    <label>GitHub Repository URL</label>
                    <input
                      type="url"
                      placeholder="https://github.com/owner/repo"
                      value={repoUrl}
                      onChange={(e) => setRepoUrl(e.target.value)}
                      required
                    />
                  </div>
                  <div className="field field-small">
                    <label>Max Files</label>
                    <input
                      type="number"
                      min={1}
                      max={10}
                      value={maxFiles}
                      onChange={(e) => setMaxFiles(e.target.value)}
                    />
                  </div>
                </div>
              </>
            ) : (
              <>
                <div className="field">
                  <label>File Name (helps detect language)</label>
                  <input
                    type="text"
                    placeholder="e.g. login.py, app.js, Main.java"
                    value={filePath}
                    onChange={(e) => setFilePath(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label>Source Code</label>
                  <textarea
                    rows={8}
                    placeholder="Paste your code here..."
                    value={codeContent}
                    onChange={(e) => setCodeContent(e.target.value)}
                    required
                  />
                </div>
              </>
            )}

            <button className="submit-btn" type="submit" disabled={loading}>
              {loading ? (
                <>
                  <Loader2 size={18} className="spin" />
                  Analyzing with AI Agents...
                </>
              ) : mode === "repo" ? (
                "Scan Repository"
              ) : (
                "Review Code"
              )}
            </button>
          </form>

          {error && <div className="error-box">{error}</div>}

          <div className="results-section">
            {results.map((item, idx) => (
              <ReportCard key={idx} filePath={item.file_path} report={item.report} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}