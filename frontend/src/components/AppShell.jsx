import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { MessageSquare, Calendar as CalIcon, FileText, Inbox, Settings as SettingsIcon, LogOut, Activity } from "lucide-react";

const nav = [
  { to: "/chat", label: "Chat", icon: MessageSquare, testid: "nav-chat" },
  { to: "/calendar", label: "Calendar", icon: CalIcon, testid: "nav-calendar" },
  { to: "/drafts", label: "Drafts", icon: FileText, testid: "nav-drafts" },
  { to: "/ideas", label: "Ideas", icon: Inbox, testid: "nav-ideas" },
  { to: "/settings", label: "Settings", icon: SettingsIcon, testid: "nav-settings" },
];

export default function AppShell({ children }) {
  const loc = useLocation();
  const navigate = useNavigate();
  const { user, logout, integrations } = useAuth();

  return (
    <div className="min-h-screen flex bg-black text-white sam-scanlines">
      {/* Sidebar */}
      <aside className="w-64 border-r border-[#1d1d22] flex flex-col bg-black" data-testid="app-sidebar">
        <div className="p-5 border-b border-[#1d1d22] sam-wave">
          <div className="flex items-center gap-2">
            <Activity size={18} className="text-[#00b3ff]" />
            <div>
              <div className="mono text-[11px] tracking-widest text-[#6b7280]">SAM · v0.1</div>
              <div className="editorial text-xl leading-none mt-0.5">Content OS</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {nav.map((item) => {
            const active = loc.pathname.startsWith(item.to);
            const Icon = item.icon;
            return (
              <Link
                key={item.to}
                to={item.to}
                data-testid={item.testid}
                className={`flex items-center gap-3 px-3 py-2 border ${active ? "border-[#00b3ff] text-[#00b3ff] bg-[#00131d]" : "border-transparent text-gray-400 hover:text-white hover:border-[#1d1d22]"} mono text-[12px] tracking-wider uppercase transition-colors`}
              >
                <Icon size={14} /> {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#1d1d22] space-y-2 text-[11px] mono">
          <div className="flex items-center justify-between">
            <span className="text-[#6b7280]">LINKEDIN</span>
            <span className={integrations.linkedin ? "text-[#10b981]" : "text-[#6b7280]"} data-testid="status-linkedin">
              {integrations.linkedin ? "CONNECTED" : "OFF"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-[#6b7280]">GOOGLE</span>
            <span className={integrations.google ? "text-[#10b981]" : "text-[#6b7280]"} data-testid="status-google">
              {integrations.google ? "CONNECTED" : "OFF"}
            </span>
          </div>
        </div>

        <div className="p-3 border-t border-[#1d1d22] flex items-center justify-between">
          <div className="truncate">
            <div className="text-xs text-[#6b7280] mono">SIGNED IN</div>
            <div className="text-sm truncate" data-testid="current-user-name">{user?.name || user?.email}</div>
          </div>
          <button
            onClick={logout}
            data-testid="logout-button"
            className="btn-sam-ghost px-2 py-1 text-xs mono"
            title="Log out"
          >
            <LogOut size={14} />
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-hidden" data-testid="app-main">{children}</main>
    </div>
  );
}
