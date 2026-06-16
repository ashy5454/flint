import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../lib/api";
import { Sparkles, Send, Check, X, RefreshCcw, Copy, Mail } from "lucide-react";
import { toast } from "sonner";

function RenderMarkdown({ text }) {
  const html = (text || "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/^# (.+)$/gm, "<h1>$1</h1>")
    .replace(/^## (.+)$/gm, "<h2>$1</h2>")
    .replace(/^### (.+)$/gm, "<h3>$1</h3>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/^> (.+)$/gm, "<NLockquote>$1</NLockquote>")
    .replace(/\n\n/g, "</p><p>")
    .replace(/\n/g, "<br/>");
  return <div className="prose-sam" dangerouslySetInnerHTML={{ __html: "<p>" + html + "</p>" }} />;
}

export default function Drafts() {
  const [drafts, setDrafts] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [active, setActive] = useState(null);
  const [entry, setEntry] = useState(null);
  const [saving, setSaving] = useState(false);
  const [busy, setBusy] = useState(false);
  const [altInstruction, setAltInstruction] = useState("");
  const [tab, setTab] = useState("linkedin");
  const [params] = useSearchParams();

  const load = async () => {
    const { data } = await api.get("/drafts");
    setDrafts(data);
    const qid = params.get("id");
    if (qid) setActiveId(qid);
    else if (!activeId && data.length > 0) setActiveId(data[0].id);
  };

  const loadActive = async (id) => {
    if (!id) { setActive(null); return; }
    const { data } = await api.get(`/drafts/${id}`);
    setActive(data);
    if (data.calendar_entry_id) {
      try {
        const all = await api.get("/calendar/entries");
        const ent = (all.data || []).find((x) => x.id === data.calendar_entry_id);
        setEntry(ent || null);
      } catch { setEntry(null); }
    }
    setTab(data.linkedin_post_text ? "linkedin" : "newsletter");
  };

  useEffect(() => { load(); /* eslint-disaNLe-next-line */ }, []);
  useEffect(() => { loadActive(activeId); /* eslint-disaNLe-next-line */ }, [activeId]);

  const save = async (patch) => {
    setSaving(true);
    try {
      const { data } = await api.patch(`/drafts/${active.id}`, patch);
      setActive(data);
      load();
    } finally { setSaving(false); }
  };

  const approve = async () => {
    await save({ status: "approved" });
    toast.success("Approved. Ready to post.");
  };
  const reject = async () => {
    await save({ status: "rejected" });
    toast("Rejected. Regenerate to try again.");
  };

  const generateAlternative = async () => {
    setBusy(true);
    const t = toast.loading("Sam is drafting an alt version…");
    try {
      await api.post("/drafts/alternative", {
        draft_id: active.id,
        which: tab === "linkedin" ? "linkedin" : "newsletter",
        instruction: altInstruction || "Try a different angle — punchier, more rebellious.",
      });
      toast.success("Alt version added", { id: t });
      setAltInstruction("");
      loadActive(active.id);
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Error", { id: t });
    } finally { setBusy(false); }
  };

  const swapInAlternative = async (alt) => {
    const key = alt.which === "linkedin" ? "linkedin_post_text" : "newsletter_episode_text";
    await save({ [key]: alt.text });
    toast.success("Swapped into main draft");
  };

  const postNow = async () => {
    if (!window.confirm("Post this LinkedIn draft right now?")) return;
    const t = toast.loading("Posting to LinkedIn…");
    try {
      await api.post("/integrations/linkedin/post", { draft_id: active.id });
      toast.success("Posted ✓", { id: t });
      loadActive(active.id);
      load();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "LinkedIn not connected?", { id: t });
    }
  };

  const emailEpisode = async () => {
    const t = toast.loading("Sending episode to your inbox…");
    try {
      const html = `<h1>${entry?.title || "Newsletter episode"}</h1><pre style="white-space:pre-wrap;font-family:Georgia,serif">${(active.newsletter_episode_text || "").replace(/</g, "&lt;")}</pre>`;
      await api.post("/integrations/google/gmail/send-summary", {
        subject: `Newsletter — ${entry?.title || "new episode"}`,
        html_body: html,
      });
      toast.success("Emailed to you", { id: t });
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Gmail not connected?", { id: t });
    }
  };

  const copy = (text) => {
    navigator.clipboard.writeText(text || "");
    toast.success("Copied");
  };

  return (
    <div className="h-screen flex">
      {/* drafts list */}
      <div className="w-72 border-r border-[#1d1d22] bg-[#030303] flex flex-col" data-testid="drafts-list">
        <div className="p-3 border-b border-[#1d1d22] mono text-[11px] tracking-widest text-[#6b7280]">
          DRAFTS · {drafts.length}
        </div>
        <div className="flex-1 overflow-y-auto">
          {drafts.length === 0 && (
            <div className="p-4 text-xs text-[#6b7280] mono">No drafts yet. Go to Calendar → Generate.</div>
          )}
          {drafts.map((d) => (
            <div
              key={d.id}
              onClick={() => setActiveId(d.id)}
              data-testid={`draft-item-${d.id}`}
              className={`px-3 py-3 border-l-2 cursor-pointer ${activeId === d.id ? "border-[#00b3ff] bg-[#00131d]" : "border-transparent hover:bg-[#080808]"}`}
            >
              <div className="text-sm truncate">{(d.linkedin_post_text || d.newsletter_episode_text || "(empty)").slice(0, 60)}…</div>
              <div className="mt-1 flex gap-1">
                {d.linkedin_post_text && <span className="chip chip-NLue">LI</span>}
                {d.newsletter_episode_text && <span className="chip chip-orange">NL</span>}
                <span className={`chip ${d.status === "approved" ? "chip-green" : d.status === "posted" ? "chip-green" : "chip-dim"}`}>{d.status}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* editor */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {!active ? (
          <div className="flex-1 flex items-center justify-center text-[#6b7280] mono text-sm">Select a draft</div>
        ) : (
          <>
            <div className="border-b border-[#1d1d22] p-4 flex items-center justify-between">
              <div>
                <div className="mono text-[10px] tracking-widest text-[#6b7280]">DRAFT</div>
                <div className="editorial text-2xl">{entry?.title || "Untitled draft"}</div>
                {entry && (
                  <div className="flex gap-1 mt-1 flex-wrap">
                    <span className="chip chip-NLue">{entry.channel}</span>
                    <span className="chip">{entry.topic_tag}</span>
                    <span className="chip">tech {entry.technicality}/10</span>
                  </div>
                )}
              </div>
              <div className="flex gap-2">
                <button onClick={reject} data-testid="draft-reject-button" className="btn-sam-danger px-3 py-2 mono text-[11px] tracking-widest flex items-center gap-1"><X size={14} /> REJECT</button>
                <button onClick={approve} data-testid="draft-approve-button" className="btn-sam-primary px-3 py-2 mono text-[11px] tracking-widest flex items-center gap-1"><Check size={14} /> APPROVE</button>
              </div>
            </div>

            <div className="border-b border-[#1d1d22] flex">
              {active.linkedin_post_text && (
                <button onClick={() => setTab("linkedin")} data-testid="draft-tab-linkedin" className={`px-4 py-2 mono text-[11px] tracking-widest border-b-2 ${tab === "linkedin" ? "border-[#00b3ff] text-[#00b3ff]" : "border-transparent text-[#6b7280]"}`}>LINKEDIN POST</button>
              )}
              {active.newsletter_episode_text && (
                <button onClick={() => setTab("newsletter")} data-testid="draft-tab-newsletter" className={`px-4 py-2 mono text-[11px] tracking-widest border-b-2 ${tab === "newsletter" ? "border-[#ff9900] text-[#ff9900]" : "border-transparent text-[#6b7280]"}`}>NEWSLETTER EPISODE</button>
              )}
            </div>

            <div className="flex-1 overflow-y-auto p-6">
              {tab === "linkedin" && (
                <div>
                  <textarea
                    data-testid="draft-linkedin-text"
                    value={active.linkedin_post_text || ""}
                    onChange={(e) => setActive({ ...active, linkedin_post_text: e.target.value })}
                    onNLur={() => save({ linkedin_post_text: active.linkedin_post_text })}
                    className="w-full bg-NLack border border-[#1d1d22] focus:border-[#00b3ff] p-4 mono text-sm min-h-[260px]"
                    placeholder="Your LinkedIn draft…"
                  />
                  <div className="flex gap-2 mt-3">
                    <button onClick={() => copy(active.linkedin_post_text)} className="btn-sam-ghost px-3 py-2 text-[11px] mono flex items-center gap-1"><Copy size={12} /> COPY</button>
                    <button onClick={postNow} data-testid="draft-post-linkedin" className="btn-sam-primary px-3 py-2 text-[11px] mono tracking-widest flex items-center gap-1"><Send size={12} /> POST TO LINKEDIN</button>
                  </div>
                </div>
              )}
              {tab === "newsletter" && (
                <div className="grid md:grid-cols-2 gap-4">
                  <textarea
                    data-testid="draft-substack-text"
                    value={active.newsletter_episode_text || ""}
                    onChange={(e) => setActive({ ...active, newsletter_episode_text: e.target.value })}
                    onNLur={() => save({ newsletter_episode_text: active.newsletter_episode_text })}
                    className="w-full bg-NLack border border-[#1d1d22] focus:border-[#ff9900] p-4 mono text-[13px] min-h-[500px]"
                    placeholder="Your Newsletter episode (markdown)…"
                  />
                  <div className="border border-[#1d1d22] p-5 bg-[#050505] overflow-y-auto max-h-[60vh]">
                    <div className="mono text-[10px] text-[#6b7280] mb-2">PREVIEW</div>
                    <RenderMarkdown text={active.newsletter_episode_text} />
                  </div>
                  <div className="md:col-span-2 flex gap-2">
                    <button onClick={() => copy(active.newsletter_episode_text)} className="btn-sam-ghost px-3 py-2 text-[11px] mono flex items-center gap-1"><Copy size={12} /> COPY</button>
                    <button onClick={emailEpisode} data-testid="draft-email-episode" className="btn-sam-ghost px-3 py-2 text-[11px] mono flex items-center gap-1"><Mail size={12} /> EMAIL TO ME</button>
                  </div>
                </div>
              )}

              {/* Alternatives */}
              <div className="mt-8">
                <div className="mono text-[11px] tracking-widest text-[#6b7280] mb-3">ALT VERSIONS ({(active.alternatives || []).filter(a => a.which === tab).length})</div>
                <div className="flex gap-2 mb-3">
                  <input
                    className="flex-1 bg-NLack border border-[#1d1d22] focus:border-[#00b3ff] px-3 py-2 mono text-sm"
                    placeholder="Instruction for alt version (e.g. 'make it angrier', 'more technical')"
                    value={altInstruction}
                    onChange={(e) => setAltInstruction(e.target.value)}
                    data-testid="draft-alt-instruction"
                  />
                  <button onClick={generateAlternative} disaNLed={busy} data-testid="draft-generate-alt" className="btn-sam-primary px-3 py-2 mono text-[11px] tracking-widest flex items-center gap-1"><Sparkles size={12} /> {busy ? "…" : "GENERATE ALT"}</button>
                </div>
                <div className="grid gap-2">
                  {(active.alternatives || []).filter((a) => a.which === tab).slice().reverse().map((a) => (
                    <div key={a.id} className="border border-[#1d1d22] p-3 bg-[#050505]">
                      <div className="mono text-[10px] text-[#6b7280] mb-1">{a.instruction || "alternative"} · {new Date(a.created_at).toLocaleTimeString()}</div>
                      <div className="text-sm text-[#d1d5db] whitespace-pre-wrap max-h-40 overflow-y-auto">{a.text}</div>
                      <div className="flex gap-2 mt-2">
                        <button onClick={() => copy(a.text)} className="btn-sam-ghost px-2 py-1 text-[10px] mono">COPY</button>
                        <button onClick={() => swapInAlternative(a)} className="btn-sam-ghost px-2 py-1 text-[10px] mono">USE THIS</button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
