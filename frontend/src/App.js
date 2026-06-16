import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import "@/App.css";
import "@/index.css";
import { AuthProvider, useAuth } from "@/lib/auth";
import AppShell from "@/components/AppShell";
import Login from "@/pages/Login";
import Chat from "@/pages/Chat";
import CalendarPage from "@/pages/CalendarPage";
import Drafts from "@/pages/Drafts";
import Ideas from "@/pages/Ideas";
import Settings from "@/pages/Settings";
import { Toaster } from "@/components/ui/sonner";

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="mono text-xs text-[#00b3ff]">
          <span className="osc-dot" /><span className="osc-dot" /><span className="osc-dot" />
        </div>
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <AppShell>{children}</AppShell>;
}

function App() {
  return (
    <div className="App">
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/" element={<Navigate to="/chat" replace />} />
            <Route path="/chat" element={<Protected><Chat /></Protected>} />
            <Route path="/calendar" element={<Protected><CalendarPage /></Protected>} />
            <Route path="/drafts" element={<Protected><Drafts /></Protected>} />
            <Route path="/ideas" element={<Protected><Ideas /></Protected>} />
            <Route path="/settings" element={<Protected><Settings /></Protected>} />
            <Route path="*" element={<Navigate to="/chat" replace />} />
          </Routes>
        </BrowserRouter>
        <Toaster theme="dark" position="bottom-right" toastOptions={{
          style: { background: "#050505", border: "1px solid #1d1d22", color: "#f3f4f6", fontFamily: "JetBrains Mono, monospace", fontSize: "12px" }
        }} />
      </AuthProvider>
    </div>
  );
}

export default App;
