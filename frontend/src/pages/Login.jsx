import { useState } from "react";
import { useNavigate, Navigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { Activity } from "lucide-react";

export default function Login() {
  const { user, loading, login, signup } = useAuth();
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  if (!loading && user) return <Navigate to="/chat" replace />;

  const onSubmit = async (e) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      if (mode === "login") await login(email, password);
      else await signup(email, password, name || email.split("@")[0]);
      nav("/chat");
    } catch (e) {
      setErr(e?.response?.data?.detail || "Something broke.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-black text-white flex items-center justify-center sam-scanlines p-6">
      <div className="w-full max-w-md border border-[#1d1d22] bg-[#050505] p-8 sam-wave" data-testid="auth-card">
        <div className="flex items-center gap-2 mb-1">
          <Activity size={16} className="text-[#00b3ff]" />
          <div className="mono text-[11px] tracking-widest text-[#6b7280]">SAM · ACCESS</div>
        </div>
        <h1 className="editorial text-4xl leading-tight mb-2">
          {mode === "login" ? "Welcome back." : "Build your brain-native OS."}
        </h1>
        <p className="text-sm text-[#9ca3af] mb-6">
          {mode === "login"
            ? "Sam remembers everything you've been thinking about."
            : "Sign up and start shipping your content."}
        </p>

        <form onSubmit={onSubmit} className="space-y-3">
          {mode === "signup" && (
            <input
              data-testid="signup-name-input"
              className="w-full bg-black border border-[#1d1d22] px-3 py-2 text-sm mono focus:border-[#00b3ff]"
              placeholder="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          )}
          <input
            data-testid="auth-email-input"
            type="email"
            required
            className="w-full bg-black border border-[#1d1d22] px-3 py-2 text-sm mono focus:border-[#00b3ff]"
            placeholder="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <input
            data-testid="auth-password-input"
            type="password"
            required
            minLength={6}
            className="w-full bg-black border border-[#1d1d22] px-3 py-2 text-sm mono focus:border-[#00b3ff]"
            placeholder="password (min 6)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {err && <div className="text-xs mono text-[#ff5c5c]" data-testid="auth-error">{err}</div>}
          <button
            data-testid="auth-submit-button"
            type="submit"
            disabled={busy}
            className="btn-sam-primary w-full py-2 mono text-[12px] tracking-widest uppercase"
          >
            {busy ? "…" : mode === "login" ? "Enter" : "Create account"}
          </button>
        </form>

        <div className="mt-5 text-xs mono text-[#6b7280] flex items-center justify-between">
          <span>{mode === "login" ? "No account yet?" : "Already have one?"}</span>
          <button
            data-testid="auth-toggle-mode"
            type="button"
            onClick={() => setMode(mode === "login" ? "signup" : "login")}
            className="text-[#00b3ff] hover:underline"
          >
            {mode === "login" ? "SIGN UP" : "LOG IN"} →
          </button>
        </div>
      </div>
    </div>
  );
}
