import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { Plus, Trash2, Mail, RefreshCcw } from "lucide-react";
import { toast } from "sonner";

export default function Ideas() {
  const [ideas, setIdeas] = useState([]);
  const [gmail, setGmail] = useState([]);
  const [gmailNote, setGmailNote] = useState("");
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/ideas");
      setIdeas(data);
    } finally { setLoading(false); }
  };

  const fetchGmail = async () => {
    const t = toast.loading("Fetching Sam/Ideas label…");
    try {
      const { data } = await api.get("/integrations/google/gmail/ideas");
      setGmail(data.messages || []);
      setGmailNote(data.note || "");
      toast.success(`Pulled ${data.messages?.length || 0} emails`, { id: t });
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Connect Google first", { id: t });
    }
  };

  useEffect(() => { load(); }, []);

  const add = async () => {
    if (!text.trim()) return;
    try {
      await api.post("/ideas", { content: text.trim(), source: "manual" });
      setText("");
      load();
    } catch { toast.error("Error"); }
  };
  const remove = async (id) => {
    await api.delete(`/ideas/${id}`);
    load();
  };

  const importEmailAsIdea = async (m) => {
    try {
      await api.post("/ideas", {
        content: `EMAIL: ${m.subject}\nFrom: ${m.from}\n\n${m.snippet}`,
        source: "email",
        tags: ["from-gmail"],
      });
      toast.success("Saved as idea");
      load();
    } catch { toast.error("Error"); }
  };

  return (
    <div className="h-screen overflow-y-auto p-8">
      <div className="flex items-center justify-between mb-4">
        <div>
          <div className="mono text-[10px] tracking-widest text-[#6b7280]">IDEAS INBOX</div>
          <h1 className="editorial text-4xl">Raw material</h1>
          <p className="text-sm text-[#9ca3af] mt-1">Thoughts, screenshots, half-formed claims. Sam turns these into posts.</p>
        </div>
        <button onClick={fetchGmail} data-testid="ideas-pull-gmail" className="btn-sam-ghost px-3 py-2 mono text-[11px] tracking-widest flex items-center gap-1"><Mail size={12} /> PULL SAM/IDEAS</button>
      </div>

      <div className="flex gap-2 mb-6">
        <input
          className="flex-1 bg-black border border-[#1d1d22] focus:border-[#00b3ff] px-3 py-2 mono text-sm"
          placeholder="drop a thought, a link, a half-formed claim…"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && add()}
          data-testid="ideas-input"
        />
        <button onClick={add} data-testid="ideas-add-button" className="btn-sam-primary px-3 py-2 mono text-[11px] tracking-widest flex items-center gap-1"><Plus size={12} /> ADD</button>
      </div>

      {gmailNote && <div className="mono text-xs text-[#ff9900] mb-3">{gmailNote}</div>}
      {gmail.length > 0 && (
        <div className="mb-8">
          <div className="mono text-[11px] tracking-widest text-[#6b7280] mb-2">FROM GMAIL / SAM/IDEAS LABEL</div>
          <div className="grid gap-2">
            {gmail.map((m) => (
              <div key={m.id} className="border border-[#1d1d22] p-3 bg-[#050505] flex items-start justify-between gap-3">
                <div className="flex-1">
                  <div className="text-sm font-medium">{m.subject}</div>
                  <div className="mono text-[10px] text-[#6b7280]">{m.from} · {m.date}</div>
                  <div className="text-sm text-[#9ca3af] mt-1">{m.snippet}</div>
                </div>
                <button onClick={() => importEmailAsIdea(m)} className="btn-sam-ghost px-3 py-1 text-[11px] mono whitespace-nowrap">+ IDEA</button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="mono text-[11px] tracking-widest text-[#6b7280] mb-2">CAPTURED</div>
      {loading && <div className="mono text-xs text-[#6b7280]">Loading…</div>}
      {!loading && ideas.length === 0 && (
        <div className="border border-dashed border-[#1d1d22] p-6 text-center text-[#6b7280] mono text-sm" data-testid="ideas-empty">
          No ideas yet. Start dumping.
        </div>
      )}
      <div className="grid gap-2">
        {ideas.map((i) => (
          <div key={i.id} data-testid={`idea-${i.id}`} className="border border-[#1d1d22] p-3 bg-[#050505] flex items-start justify-between gap-3">
            <div className="flex-1">
              <div className="text-sm whitespace-pre-wrap">{i.content}</div>
              <div className="flex items-center gap-2 mt-2">
                <span className={`chip ${i.source === "email" ? "chip-orange" : i.source === "chat" ? "chip-blue" : ""}`}>{i.source}</span>
                <span className="mono text-[10px] text-[#6b7280]">{new Date(i.created_at).toLocaleString()}</span>
              </div>
            </div>
            <button onClick={() => remove(i.id)} data-testid={`idea-delete-${i.id}`} className="btn-sam-danger px-2 py-1 text-[10px] mono"><Trash2 size={11} /></button>
          </div>
        ))}
      </div>
    </div>
  );
}
