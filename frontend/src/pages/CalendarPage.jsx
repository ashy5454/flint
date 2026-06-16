import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { Plus, Trash2, Sparkles, Clock, ChevronLeft, ChevronRight, LayoutGrid, List } from "lucide-react";
import { toast } from "sonner";
import { useNavigate } from "react-router-dom";

const CHANNELS = [
  { value: "linkedin", label: "LinkedIn" },
  { value: "newsletter", label: "Newsletter (Long-form)" },
  { value: "both", label: "Both" },
];
const TOPICS = ["Entrepreneurship", "Brain-native AI", "Computational Neuroscience", "Student Journey"];
const AUDIENCES = ["researchers", "founders", "investors", "mixed"];

// grid config — show 6AM to 11PM in 1-hour rows
const START_HOUR = 6;
const END_HOUR = 23;
const HOURS = Array.from({ length: END_HOUR - START_HOUR + 1 }, (_, i) => i + START_HOUR);
const ROW_H = 48; // px per hour slot

function startOfWeek(d) {
  const date = new Date(d);
  const day = date.getDay(); // 0=Sun
  const diff = (day === 0 ? -6 : 1 - day); // make Monday the start
  date.setDate(date.getDate() + diff);
  date.setHours(0, 0, 0, 0);
  return date;
}
function fmtMonthDay(d) { return d.toLocaleString(undefined, { month: "short", day: "numeric" }); }
function fmtWeekday(d) { return d.toLocaleString(undefined, { weekday: "short" }); }
function isoLocalToUtc(localStr) { return new Date(localStr).toISOString(); }
function utcToLocalInput(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
function channelColor(c) {
  if (c === "linkedin") return { border: "#00b3ff", bg: "rgba(0,179,255,0.15)" };
  if (c === "newsletter") return { border: "#ff9900", bg: "rgba(255,153,0,0.15)" };
  return { border: "#a855f7", bg: "rgba(168,85,247,0.15)" };
}
function statusChip(status) {
  const map = {
    planned: "chip-dim", drafted: "chip-blue", approved: "chip-orange",
    scheduled: "chip-orange", posted: "chip-green", skipped: "chip-dim",
  };
  return map[status] || "chip-dim";
}

export default function CalendarPage() {
  const [entries, setEntries] = useState([]);
  const [googleEvents, setGoogleEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState(null);
  const [view, setView] = useState("grid"); // 'grid' | 'list'
  const [weekStart, setWeekStart] = useState(() => startOfWeek(new Date()));
  const [dragId, setDragId] = useState(null);
  const navigate = useNavigate();

  const [form, setForm] = useState({
    channel: "linkedin", topic_tag: "Brain-native AI", scheduled_at: "",
    target_audience: "mixed", technicality: 6, title: "", description: "",
  });

  const load = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/calendar/entries");
      setEntries(data);
      try {
        const g = await api.get("/integrations/google/calendar/events");
        setGoogleEvents(g.data || []);
      } catch { setGoogleEvents([]); }
    } finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const days = useMemo(() => {
    return Array.from({ length: 7 }, (_, i) => {
      const d = new Date(weekStart); d.setDate(d.getDate() + i); return d;
    });
  }, [weekStart]);

  const prevWeek = () => { const d = new Date(weekStart); d.setDate(d.getDate() - 7); setWeekStart(d); };
  const nextWeek = () => { const d = new Date(weekStart); d.setDate(d.getDate() + 7); setWeekStart(d); };
  const thisWeek = () => setWeekStart(startOfWeek(new Date()));

  const suggestSlot = async () => {
    try {
      const { data } = await api.post("/calendar/suggest-slot");
      setForm((f) => ({ ...f, scheduled_at: utcToLocalInput(data.scheduled_at) }));
    } catch { toast.error("Couldn't suggest a slot"); }
  };

  const openNew = async (prefill) => {
    setEditing(null);
    setForm({
      channel: "linkedin", topic_tag: "Brain-native AI",
      scheduled_at: prefill?.scheduled_at || "",
      target_audience: "mixed", technicality: 6, title: "", description: "",
    });
    setShowForm(true);
    if (!prefill?.scheduled_at) await suggestSlot();
  };

  const openEdit = (e) => {
    setEditing(e);
    setForm({
      channel: e.channel, topic_tag: e.topic_tag,
      scheduled_at: utcToLocalInput(e.scheduled_at),
      target_audience: e.target_audience, technicality: e.technicality,
      title: e.title, description: e.description || "",
    });
    setShowForm(true);
  };

  const save = async () => {
    if (!form.title.trim() || !form.scheduled_at) { toast.error("Need title + date/time"); return; }
    const payload = { ...form, scheduled_at: isoLocalToUtc(form.scheduled_at), technicality: Number(form.technicality) };
    try {
      if (editing) { await api.patch(`/calendar/entries/${editing.id}`, payload); toast.success("Updated"); }
      else { await api.post("/calendar/entries", payload); toast.success("Added"); }
      setShowForm(false); load();
    } catch (e) { toast.error(e?.response?.data?.detail || "Error"); }
  };

  const remove = async (id) => {
    if (!window.confirm("Delete this post + its draft?")) return;
    await api.delete(`/calendar/entries/${id}`); load();
  };

  const generateDraft = async (entry) => {
    const t = toast.loading("Sam is writing…");
    try {
      const { data } = await api.post("/drafts/generate", { calendar_entry_id: entry.id });
      toast.success("Draft ready", { id: t });
      navigate(`/drafts?id=${data.id}`);
    } catch (e) { toast.error(e?.response?.data?.detail || "Gemini error", { id: t }); }
  };

  const createGoogleBlock = async (entry, kind) => {
    const startIso = new Date(entry.scheduled_at);
    if (kind === "research") startIso.setHours(startIso.getHours() - 24);
    else startIso.setHours(startIso.getHours() - 2);
    try {
      await api.post("/integrations/google/calendar/block", {
        calendar_entry_id: entry.id, kind,
        start_iso: startIso.toISOString(), minutes: kind === "research" ? 60 : 45,
      });
      toast.success(`${kind} block created`); load();
    } catch (e) { toast.error(e?.response?.data?.detail || "Google not connected"); }
  };

  // ----- DnD -----
  const onDragStart = (id) => (ev) => {
    setDragId(id);
    try { ev.dataTransfer.effectAllowed = "move"; ev.dataTransfer.setData("text/plain", id); } catch {}
  };
  const onDragOver = (ev) => { ev.preventDefault(); ev.dataTransfer.dropEffect = "move"; };
  const onDrop = (day, hour) => async (ev) => {
    ev.preventDefault();
    const id = dragId || ev.dataTransfer.getData("text/plain");
    setDragId(null);
    if (!id) return;
    const entry = entries.find((e) => e.id === id);
    if (!entry) return;
    // Preserve minutes
    const prev = new Date(entry.scheduled_at);
    const dropDate = new Date(day);
    dropDate.setHours(hour, prev.getMinutes(), 0, 0);
    const nextIso = dropDate.toISOString();
    if (nextIso === new Date(entry.scheduled_at).toISOString()) return;
    // optimistic update
    setEntries((es) => es.map((e) => e.id === id ? { ...e, scheduled_at: nextIso } : e));
    try {
      await api.patch(`/calendar/entries/${id}`, { scheduled_at: nextIso });
      toast.success("Moved");
    } catch (e) { toast.error("Move failed"); load(); }
  };

  // group entries by day-index (0-6) and starting hour
  const entriesByCell = useMemo(() => {
    const map = {};
    entries.forEach((e) => {
      const d = new Date(e.scheduled_at);
      const dayIdx = days.findIndex((day) => day.toDateString() === d.toDateString());
      if (dayIdx < 0) return;
      const h = d.getHours();
      const key = `${dayIdx}:${h}`;
      (map[key] = map[key] || []).push(e);
    });
    return map;
  }, [entries, days]);

  const googleByCell = useMemo(() => {
    const map = {};
    googleEvents.forEach((ev) => {
      if (!ev.start) return;
      const d = new Date(ev.start);
      const dayIdx = days.findIndex((day) => day.toDateString() === d.toDateString());
      if (dayIdx < 0) return;
      const h = d.getHours();
      const key = `${dayIdx}:${h}`;
      (map[key] = map[key] || []).push(ev);
    });
    return map;
  }, [googleEvents, days]);

  return (
    <div className="h-screen overflow-y-auto p-6">
      <div className="flex items-center justify-between mb-4 flex-wrap gap-3">
        <div>
          <div className="mono text-[10px] tracking-widest text-[#6b7280]">CONTENT CALENDAR</div>
          <h1 className="editorial text-4xl">Rolling plan</h1>
          <p className="text-sm text-[#9ca3af] mt-1">Drag posts across days and hours. Ctrl-click to edit. Sam adapts.</p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <div className="border border-[#1d1d22] inline-flex">
            <button onClick={prevWeek} data-testid="cal-prev-week" className="px-2 py-2 hover:bg-[#0a0a0a] border-r border-[#1d1d22]"><ChevronLeft size={14} /></button>
            <button onClick={thisWeek} data-testid="cal-this-week" className="px-3 py-2 hover:bg-[#0a0a0a] mono text-[11px] tracking-widest border-r border-[#1d1d22]">TODAY</button>
            <button onClick={nextWeek} data-testid="cal-next-week" className="px-2 py-2 hover:bg-[#0a0a0a]"><ChevronRight size={14} /></button>
          </div>
          <div className="border border-[#1d1d22] inline-flex">
            <button onClick={() => setView("grid")} data-testid="cal-view-grid" className={`px-3 py-2 mono text-[11px] tracking-widest ${view === "grid" ? "bg-[#00131d] text-[#00b3ff]" : "text-[#9ca3af]"}`}><LayoutGrid size={12} className="inline mr-1" /> GRID</button>
            <button onClick={() => setView("list")} data-testid="cal-view-list" className={`px-3 py-2 mono text-[11px] tracking-widest ${view === "list" ? "bg-[#00131d] text-[#00b3ff]" : "text-[#9ca3af]"}`}><List size={12} className="inline mr-1" /> LIST</button>
          </div>
          <button onClick={() => openNew()} data-testid="calendar-new-entry-button" className="btn-sam-primary px-4 py-2 mono text-[11px] tracking-widest uppercase flex items-center gap-2"><Plus size={14} /> NEW POST</button>
        </div>
      </div>

      <div className="mono text-xs text-[#00b3ff] mb-3">
        {fmtMonthDay(days[0])} – {fmtMonthDay(days[6])}, {days[0].getFullYear()}
      </div>

      {loading && <div className="mono text-xs text-[#6b7280]">Loading…</div>}

      {!loading && view === "grid" && (
        <div className="border border-[#1d1d22] bg-[#030303]" data-testid="calendar-grid">
          {/* Header row */}
          <div className="grid" style={{ gridTemplateColumns: "56px repeat(7, 1fr)" }}>
            <div className="border-b border-r border-[#1d1d22] p-2"></div>
            {days.map((d) => {
              const isToday = d.toDateString() === new Date().toDateString();
              return (
                <div key={d.toISOString()} className={`border-b border-r border-[#1d1d22] p-2 text-center ${isToday ? "bg-[#00131d]" : ""}`}>
                  <div className="mono text-[10px] tracking-widest text-[#6b7280]">{fmtWeekday(d).toUpperCase()}</div>
                  <div className={`mono text-[13px] ${isToday ? "text-[#00b3ff]" : "text-white"}`}>{d.getDate()}</div>
                </div>
              );
            })}
          </div>
          {/* Hour rows */}
          {HOURS.map((h) => (
            <div key={h} className="grid" style={{ gridTemplateColumns: "56px repeat(7, 1fr)" }}>
              <div className="border-b border-r border-[#1d1d22] px-2 py-1 mono text-[10px] text-[#6b7280] flex items-start">
                {String(h).padStart(2, "0")}:00
              </div>
              {days.map((d, di) => {
                const key = `${di}:${h}`;
                const cellEntries = entriesByCell[key] || [];
                const cellGoogle = googleByCell[key] || [];
                return (
                  <div
                    key={`${d.toISOString()}-${h}`}
                    onDragOver={onDragOver}
                    onDrop={onDrop(d, h)}
                    onDoubleClick={() => openNew({ scheduled_at: utcToLocalInput(new Date(d.getFullYear(), d.getMonth(), d.getDate(), h, 0).toISOString()) })}
                    className="border-b border-r border-[#1d1d22] relative hover:bg-[#060606] transition-colors"
                    style={{ height: ROW_H }}
                    data-testid={`cal-cell-${di}-${h}`}
                  >
                    {cellGoogle.map((ev) => (
                      <div key={`g-${ev.id}`} className={`absolute left-0 right-0 top-0 px-1 py-0.5 text-[10px] mono truncate border-l-2 ${ev.is_sam_block ? "border-[#00b3ff] bg-[#001017] text-[#00b3ff]" : "border-[#4b5563] bg-[#0a0a0a] text-[#6b7280]"}`}
                        style={{ fontSize: 10 }}
                        title={ev.summary}
                      >
                        {ev.summary}
                      </div>
                    ))}
                    {cellEntries.map((e, i) => {
                      const col = channelColor(e.channel);
                      return (
                        <div
                          key={e.id}
                          draggable
                          onDragStart={onDragStart(e.id)}
                          onClick={(ev) => { ev.stopPropagation(); openEdit(e); }}
                          className="absolute left-1 right-1 cursor-grab active:cursor-grabbing px-2 py-1 text-[11px] border-l-2 hover:z-10 hover:shadow-[0_0_0_1px_var(--sam-blue)] transition-shadow"
                          style={{
                            top: 2 + i * 2,
                            borderColor: col.border, background: col.bg,
                            color: "#fff",
                          }}
                          data-testid={`calendar-entry-${e.id}`}
                          title={`${e.title} — drag to move`}
                        >
                          <div className="truncate mono" style={{ fontSize: 10, color: col.border }}>
                            {new Date(e.scheduled_at).toTimeString().slice(0, 5)} · {e.status}
                          </div>
                          <div className="truncate editorial" style={{ fontSize: 12, lineHeight: 1.2 }}>{e.title}</div>
                        </div>
                      );
                    })}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      )}

      {!loading && view === "list" && (
        <div className="space-y-3">
          {entries.filter(e => {
            const d = new Date(e.scheduled_at);
            return d >= days[0] && d < new Date(days[6].getTime() + 86400000);
          }).map((e) => (
            <div key={e.id} data-testid={`calendar-entry-${e.id}`} className="border border-[#1d1d22] bg-[#050505] p-4 hover:border-[#00b3ff] transition-colors">
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <span className={`chip ${e.channel === "linkedin" ? "chip-blue" : "chip-orange"}`}>{e.channel}</span>
                    <span className="chip">{e.topic_tag}</span>
                    <span className="chip">tech {e.technicality}/10</span>
                    <span className="chip">{e.target_audience}</span>
                    <span className={`chip ${statusChip(e.status)}`}>{e.status}</span>
                  </div>
                  <div className="editorial text-xl mt-1">{e.title}</div>
                  {e.description && <p className="text-sm text-[#9ca3af] mt-1">{e.description}</p>}
                  <div className="mono text-[11px] text-[#6b7280] mt-2 flex items-center gap-2">
                    <Clock size={12} /> {new Date(e.scheduled_at).toLocaleString()}
                  </div>
                </div>
                <div className="flex flex-col gap-2 items-end">
                  <button onClick={() => generateDraft(e)} data-testid={`calendar-generate-${e.id}`} className="btn-sam-primary px-3 py-1.5 text-[11px] mono tracking-wider flex items-center gap-1">
                    <Sparkles size={12} /> {e.draft_id ? "REGENERATE" : "GENERATE DRAFT"}
                  </button>
                  <div className="flex gap-1">
                    <button onClick={() => createGoogleBlock(e, "research")} className="btn-sam-ghost px-2 py-1 text-[10px] mono">+RES</button>
                    <button onClick={() => createGoogleBlock(e, "writing")} className="btn-sam-ghost px-2 py-1 text-[10px] mono">+WRT</button>
                  </div>
                  <div className="flex gap-1">
                    <button onClick={() => openEdit(e)} className="btn-sam-ghost px-2 py-1 text-[10px] mono">EDIT</button>
                    <button onClick={() => remove(e.id)} className="btn-sam-danger px-2 py-1 text-[10px] mono"><Trash2 size={11} /></button>
                  </div>
                </div>
              </div>
            </div>
          ))}
          {entries.filter(e => { const d = new Date(e.scheduled_at); return d >= days[0] && d < new Date(days[6].getTime() + 86400000); }).length === 0 && (
            <div className="border border-dashed border-[#1d1d22] p-8 text-center text-[#9ca3af]" data-testid="calendar-empty">
              <div className="editorial text-xl mb-2">Empty week.</div>
              <p className="text-sm mb-4">Double-click any grid cell, or tell Sam in chat.</p>
            </div>
          )}
        </div>
      )}

      {/* Selected entry quick actions panel (shown below grid for current week entries) */}
      {view === "grid" && (
        <div className="mt-5">
          <div className="mono text-[11px] tracking-widest text-[#6b7280] mb-2">QUICK ACTIONS · THIS WEEK</div>
          <div className="grid gap-2">
            {entries.filter(e => { const d = new Date(e.scheduled_at); return d >= days[0] && d < new Date(days[6].getTime() + 86400000); }).map((e) => {
              const col = channelColor(e.channel);
              return (
                <div key={e.id} className="flex items-center gap-3 border border-[#1d1d22] bg-[#050505] px-3 py-2">
                  <div className="w-1 h-8" style={{ background: col.border }} />
                  <div className="flex-1 min-w-0">
                    <div className="text-sm truncate">{e.title}</div>
                    <div className="mono text-[10px] text-[#6b7280]">{new Date(e.scheduled_at).toLocaleString()} · {e.channel} · {e.status}</div>
                  </div>
                  <button onClick={() => generateDraft(e)} data-testid={`calendar-generate-${e.id}`} className="btn-sam-primary px-2 py-1 text-[10px] mono"><Sparkles size={10} className="inline" /> {e.draft_id ? "REDO" : "DRAFT"}</button>
                  <button onClick={() => createGoogleBlock(e, "research")} className="btn-sam-ghost px-2 py-1 text-[10px] mono">+RES</button>
                  <button onClick={() => createGoogleBlock(e, "writing")} className="btn-sam-ghost px-2 py-1 text-[10px] mono">+WRT</button>
                  <button onClick={() => openEdit(e)} className="btn-sam-ghost px-2 py-1 text-[10px] mono">EDIT</button>
                  <button onClick={() => remove(e.id)} className="btn-sam-danger px-2 py-1 text-[10px] mono"><Trash2 size={11} /></button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {showForm && (
        <div className="fixed inset-0 bg-black/80 flex items-center justify-center p-6 z-50" onClick={() => setShowForm(false)}>
          <div className="bg-[#050505] border border-[#1d1d22] p-6 w-full max-w-xl" onClick={(e) => e.stopPropagation()} data-testid="calendar-form">
            <div className="mono text-[10px] tracking-widest text-[#6b7280] mb-1">{editing ? "EDIT ENTRY" : "NEW ENTRY"}</div>
            <h2 className="editorial text-2xl mb-4">{editing ? "Update this slot" : "Add a post to the plan"}</h2>
            <div className="space-y-3">
              <input className="w-full bg-black border border-[#1d1d22] px-3 py-2 mono text-sm" placeholder="Title / working idea" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} data-testid="form-title" />
              <textarea className="w-full bg-black border border-[#1d1d22] px-3 py-2 mono text-sm" rows={2} placeholder="Angle / description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} data-testid="form-description" />
              <div className="grid grid-cols-2 gap-3">
                <label className="block">
                  <div className="mono text-[10px] text-[#6b7280] mb-1">CHANNEL</div>
                  <select className="w-full bg-black border border-[#1d1d22] px-3 py-2 mono text-sm" value={form.channel} onChange={(e) => setForm({ ...form, channel: e.target.value })} data-testid="form-channel">
                    {CHANNELS.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
                  </select>
                </label>
                <label className="block">
                  <div className="mono text-[10px] text-[#6b7280] mb-1">TOPIC</div>
                  <select className="w-full bg-black border border-[#1d1d22] px-3 py-2 mono text-sm" value={form.topic_tag} onChange={(e) => setForm({ ...form, topic_tag: e.target.value })} data-testid="form-topic">
                    {TOPICS.map((t) => <option key={t}>{t}</option>)}
                  </select>
                </label>
                <label className="block">
                  <div className="mono text-[10px] text-[#6b7280] mb-1">AUDIENCE</div>
                  <select className="w-full bg-black border border-[#1d1d22] px-3 py-2 mono text-sm" value={form.target_audience} onChange={(e) => setForm({ ...form, target_audience: e.target.value })} data-testid="form-audience">
                    {AUDIENCES.map((a) => <option key={a}>{a}</option>)}
                  </select>
                </label>
                <label className="block">
                  <div className="mono text-[10px] text-[#6b7280] mb-1">TECHNICALITY {form.technicality}/10</div>
                  <input type="range" min="1" max="10" value={form.technicality} onChange={(e) => setForm({ ...form, technicality: e.target.value })} className="w-full accent-[#00b3ff]" data-testid="form-technicality" />
                </label>
              </div>
              <label className="block">
                <div className="mono text-[10px] text-[#6b7280] mb-1 flex items-center justify-between">
                  <span>SCHEDULED AT</span>
                  <button type="button" onClick={suggestSlot} className="text-[#00b3ff] hover:underline mono text-[10px]" data-testid="form-suggest-slot">SUGGEST SLOT ←</button>
                </div>
                <input type="datetime-local" className="w-full bg-black border border-[#1d1d22] px-3 py-2 mono text-sm" value={form.scheduled_at} onChange={(e) => setForm({ ...form, scheduled_at: e.target.value })} data-testid="form-scheduled-at" />
              </label>
            </div>
            <div className="flex justify-end gap-2 mt-5">
              <button onClick={() => setShowForm(false)} className="btn-sam-ghost px-4 py-2 mono text-[11px]">CANCEL</button>
              <button onClick={save} className="btn-sam-primary px-4 py-2 mono text-[11px] tracking-widest" data-testid="form-save">{editing ? "UPDATE" : "ADD"}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
