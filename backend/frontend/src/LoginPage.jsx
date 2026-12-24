import React from "react";

const API_BASE = import.meta.env.VITE_API_URL;;

export default function LoginPage() {
  const handleGitHubLogin = () => {
    window.location.href = `${API_BASE}/auth/github/login`;
  };

  return (
    <div style={styles.wrapper}>
      <div style={styles.card}>
        <div style={styles.badge}>LangGraph • Ruff • Bandit • Groq</div>
        <h1 style={styles.title}>Autonomous Code Review Agent</h1>
        <p style={styles.subtitle}>
          Hybrid static analysis paired with a multi-agent AI pipeline that
          catches bugs, security flaws, and quality issues—directly from your
          GitHub repositories or pasted code.
        </p>

        <button onClick={handleGitHubLogin} style={styles.button}>
          <svg
            height="20"
            width="20"
            viewBox="0 0 16 16"
            fill="currentColor"
            style={{ marginRight: "10px" }}
          >
            <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
          </svg>
          Sign in with GitHub
        </button>

        <div style={styles.features}>
          <span>✓ Multi-Agent Bug & Security Review</span>
          <span>✓ 1-Click Repo Scanning</span>
          <span>✓ Automated PR Webhooks</span>
        </div>
      </div>
    </div>
  );
}

const styles = {
  wrapper: {
    minHeight: "100vh",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    background: "radial-gradient(circle at top, #1e1b4b, #0f172a 60%)",
    padding: "24px",
    fontFamily: "Inter, system-ui, sans-serif",
    color: "#f8fafc",
  },
  card: {
    maxWidth: "520px",
    width: "100%",
    background: "rgba(30, 41, 59, 0.85)",
    border: "1px solid rgba(148, 163, 184, 0.2)",
    borderRadius: "16px",
    padding: "40px 32px",
    textAlign: "center",
    boxShadow: "0 20px 50px rgba(0, 0, 0, 0.45)",
  },
  badge: {
    display: "inline-block",
    padding: "6px 12px",
    borderRadius: "999px",
    background: "rgba(99, 102, 241, 0.18)",
    color: "#a5b4fc",
    fontSize: "12px",
    fontWeight: 600,
    marginBottom: "18px",
  },
  title: {
    fontSize: "28px",
    fontWeight: 700,
    margin: "0 0 12px",
    letterSpacing: "-0.02em",
  },
  subtitle: {
    fontSize: "15px",
    lineHeight: 1.6,
    color: "#cbd5e1",
    margin: "0 0 28px",
  },
  button: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    width: "100%",
    padding: "12px 20px",
    borderRadius: "10px",
    border: "none",
    background: "#f8fafc",
    color: "#0f172a",
    fontSize: "15px",
    fontWeight: 600,
    cursor: "pointer",
  },
  features: {
    marginTop: "24px",
    display: "flex",
    flexDirection: "column",
    gap: "6px",
    fontSize: "13px",
    color: "#94a3b8",
  },
};