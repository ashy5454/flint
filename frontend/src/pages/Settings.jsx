import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Linkedin, Mail, CalendarCheck, Plus, Trash2, Save } from "lucide-react";
import { toast } from "sonner";

const DAYS = [
  { key: "mon", label: "Mon" }, { key: "tue", label: "Tue" }, { key: "wed", label: "Wed" },
  { key: "thu", label: "Thu" }, { key: "fri", label: "Fri" }, { key: "sat", label: "Sat" }, { key: "sun", label: "Sun" },
];

export default function Settings() {
  const { integrations, refresh } = useAuth();
  const [p, setP] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    (async () => {
      const { data } = await api.get("/settings");
      setP(data);
    })();
  }, []);

  if (!p) return <div className="p-8 text-[#6b7280] mono text-xs">Loading…</div>;

  const save = async (patch) => {
    setSaving(true);
    try {
      const { data } = await api.patch("/settings", patch);
      setP(data);
      toast.success("Saved");
    } catch (e) {
      toast.error("Error");
    } finally { setSaving(false); }
  };

  const setPostingWindows = (windows) => save({ posting_windows: windows });

  const toggleDay = (dayKey) => {
    const windows = [...(p.posting_windows || [])];
    const idx = windows.findIndex((w) => w.day === dayKey);
    if (idx >= 0) windows.splice(idx, 1);
    else windows.push({ day: dayKey, times: ["09:15", "18:30"] });
    setPostingWindows(windows);
  };

  const updateTimes = (dayKey, times) => {
    const windows = (p.posting_windows || []).map((w) => w.day === dayKey ? { ...w, times } : w);
    setPostingWindows(windows);
  };

  const addTime = (dayKey) => {
    const windows = (p.posting_windows || []).map((w) => w.day === dayKey ? { ...w, times: [...w.times, "12:00"] } : w);
    setPostingWindows(windows);
  };

  const removeTime = (dayKey, idx) => {
    const windows = (p.posting_windows || []).map((w) => w.day === dayKey ? { ...w, times: w.times.filter((_, i) => i !== idx) } : w);
    setPostingWindows(windows);
  };

  const connect = async (provider) => {
    try {
      const { data } = await api.get(`/integrations/${provider}/connect`);
      window.open(data.auth_url, "_blank", "width=600,height=700");
      const listener = (e) => {
        if (e.data === `${provider}_connected`) {
          window.removeEventListener("message", listener);
          toast.success(`${provider} connected`);
          refresh();
        }
      };
      window.addEventListener("message", listener);
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Setup error");
    }
  };

  const disconnect = async (provider) => {
    await api.post(`/integrations/${provider}/disconnect`);
    toast.success(`${provider} disconnected`);
    refresh();
  };

  const toneMix = p.tone_mix || {};
  const toneTotal = Object.values(toneMix).reduce((s, v) => s + v, 0);

  return (
    <div className="h-screen overflow-y-auto p-8 max-w-4xl mx-auto">
      <div className="mb-6">
        <div className="mono text-[10px] tracking-widest text-[#6b7280]">SETTINGS · EVERYTHING IS A TOGGLE</div>
        <h1 className="editorial text-4xl">Tune Sam.</h1>
        <p className="text-sm text-[#9ca3af] mt-1">Everything here is editable by chat too — say "change max posts to 5" and Sam obeys.</p>
      </div>

      {/* Persona */}
      <section className="border border-[#1d1d22] bg-[#050505] p-5 mb-5">
        <div className="mono text-[11px] tracking-widest text-[#00b3ff] mb-3">PERSONA</div>
        <div className="grid gap-3">
          <label>
            <div className="mono text-[10px] text-[#6b7280] mb-1">NAME</div>
            <input data-testid="settings-name" className="w-full bg-black border border-[#1d1d22] px-3 py-2 mono text-sm" value={p.name || ""} onChange={(e) => setP({ ...p, name: e.target.value })} onBlur={() => save({ name: p.name })} />
          </label>
          <label>
            <div className="mono text-[10px] text-[#6b7280] mb-1">ONE-LINE BIO</div>
            <textarea data-testid="settings-bio" rows={2} className="w-full bg-black border border-[#1d1d22] px-3 py-2 mono text-sm" value={p.bio || ""} onChange={(e) => setP({ ...p, bio: e.target.value })} onBlur={() => save({ bio: p.bio })} />
          </label>
        </div>
      </section>

      {/* Tone mix */}
      <section className="border border-[#1d1d22] bg-[#050505] p-5 mb-5">
        <div className="mono text-[11px] tracking-widest text-[#00b3ff] mb-3">TONE MIX · TOTAL {toneTotal}%</div>
        <div className="grid gap-3">
          {Object.entries(toneMix).map(([k, v]) => (
            <div key={k}>
              <div className="flex items-center justify-between mono text-xs">
                <span className="text-[#9ca3af]">{k.replace(/_/g, " ")}</span>
                <span className="text-[#00b3ff]">{v}%</span>
              </div>
              <input
                type="range" min="0" max="100" value={v}
                onChange={(e) => setP({ ...p, tone_mix: { ...toneMix, [k]: Number(e.target.value) } })}
                onMouseUp={() => save({ tone_mix: p.tone_mix })}
                onTouchEnd={() => save({ tone_mix: p.tone_mix })}
                className="w-full accent-[#00b3ff]"
                data-testid={`settings-tone-${k}`}
              />
            </div>
          ))}
        </div>
      </section>

      {/* Content dials */}
      <section className="border border-[#1d1d22] bg-[#050505] p-5 mb-5">
        <div className="mono text-[11px] tracking-widest text-[#00b3ff] mb-3">CONTENT DIALS</div>
        <div className="grid grid-cols-2 gap-4">
          <label>
            <div className="mono text-[10px] text-[#6b7280] mb-1">DEFAULT TECHNICALITY · {p.default_technicality}/10</div>
            <input type="range" min="1" max="10" value={p.default_technicality} onChange={(e) => setP({ ...p, default_technicality: Number(e.target.value) })} onMouseUp={() => save({ default_technicality: p.default_technicality })} className="w-full accent-[#00b3ff]" data-testid="settings-technicality" />
          </label>
          <label>
            <div className="mono text-[10px] text-[#6b7280] mb-1">MAX POSTS PER WEEK · {p.max_posts_per_week}</div>
            <input type="range" min="1" max="14" value={p.max_posts_per_week} onChange={(e) => setP({ ...p, max_posts_per_week: Number(e.target.value) })} onMouseUp={() => save({ max_posts_per_week: p.max_posts_per_week })} className="w-full accent-[#00b3ff]" data-testid="settings-max-posts" />
          </label>
          <label className="col-span-2 flex items-center gap-3">
            <input type="checkbox" checked={!!p.autopilot} onChange={(e) => save({ autopilot: e.target.checked })} className="w-4 h-4 accent-[#ff9900]" data-testid="settings-autopilot" />
            <div>
              <div className="mono text-xs">AUTOPILOT</div>
              <div className="text-[11px] text-[#6b7280]">If ON, approved drafts auto-post to LinkedIn at their scheduled time. OFF = you click post.</div>
            </div>
          </label>
        </div>
      </section>

      {/* Posting windows */}
      <section className="border border-[#1d1d22] bg-[#050505] p-5 mb-5">
        <div className="mono text-[11px] tracking-widest text-[#00b3ff] mb-3">POSTING WINDOWS · {p.timezone || "Asia/Kolkata"}</div>
        <div className="flex flex-wrap gap-2 mb-4">
          {DAYS.map((d) => {
            const enabled = (p.posting_windows || []).some((w) => w.day === d.key);
            return (
              <button
                key={d.key}
                onClick={() => toggleDay(d.key)}
                data-testid={`settings-day-${d.key}`}
                className={`chip ${enabled ? "chip-blue" : ""}`}
              >
                {d.label}
              </button>
            );
          })}
        </div>
        <div className="grid gap-3">
          {(p.posting_windows || []).map((w) => (
            <div key={w.day} className="border border-[#1d1d22] p-3">
              <div className="flex items-center justify-between mb-2">
                <div className="mono text-xs uppercase">{w.day}</div>
                <button onClick={() => addTime(w.day)} className="btn-sam-ghost px-2 py-1 text-[10px] mono">+ TIME</button>
              </div>
              <div className="flex flex-wrap gap-2">
                {w.times.map((t, i) => (
                  <div key={i} className="flex items-center gap-1 border border-[#1d1d22] px-2 py-1">
                    <input
                      type="time" value={t}
                      onChange={(e) => {
                        const nt = [...w.times]; nt[i] = e.target.value; updateTimes(w.day, nt);
                      }}
                      className="bg-black mono text-xs outline-none"
                    />
                    <button onClick={() => removeTime(w.day, i)} className="text-[#ff5c5c]"><Trash2 size={11} /></button>
                  </div>
                ))}
              </div>
            </div>
          ))}
          {(p.posting_windows || []).length === 0 && <div className="mono text-xs text-[#6b7280]">No days selected. Toggle some above.</div>}
        </div>
      </section>

      {/* Integrations */}
      <section className="border border-[#1d1d22] bg-[#050505] p-5 mb-5">
        <div className="mono text-[11px] tracking-widest text-[#00b3ff] mb-3">INTEGRATIONS</div>
        <div className="grid gap-3">
          <div className="flex items-center justify-between border border-[#1d1d22] p-3">
            <div className="flex items-center gap-3">
              <Linkedin size={18} className="text-[#00b3ff]" />
              <div>
                <div className="text-sm">LinkedIn</div>
                <div className="mono text-[11px] text-[#6b7280]">Draft, schedule, auto-post.</div>
              </div>
            </div>
            {integrations.linkedin
              ? <button onClick={() => disconnect("linkedin")} data-testid="integration-linkedin-disconnect" className="btn-sam-danger px-3 py-1.5 mono text-[11px]">DISCONNECT</button>
              : <button onClick={() => connect("linkedin")} data-testid="integration-linkedin-connect" className="btn-sam-primary px-3 py-1.5 mono text-[11px] tracking-widest">CONNECT</button>}
          </div>

          <div className="flex items-center justify-between border border-[#1d1d22] p-3">
            <div className="flex items-center gap-3">
              <CalendarCheck size={18} className="text-[#ff9900]" />
              <div>
                <div className="text-sm">Google (Calendar + Gmail)</div>
                <div className="mono text-[11px] text-[#6b7280]">Auto-block research/writing time. Pull ideas from "Sam/Ideas" label.</div>
              </div>
            </div>
            {integrations.google
              ? <button onClick={() => disconnect("google")} data-testid="integration-google-disconnect" className="btn-sam-danger px-3 py-1.5 mono text-[11px]">DISCONNECT</button>
              : <button onClick={() => connect("google")} data-testid="integration-google-connect" className="btn-sam-primary px-3 py-1.5 mono text-[11px] tracking-widest">CONNECT</button>}
          </div>
        </div>
      </section>

      <div className="mono text-[10px] text-[#6b7280] text-center py-4">
        Sam · v0.1 · newsletter
      </div>
    </div>
  );
}
