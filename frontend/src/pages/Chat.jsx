import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { Send, Plus, Trash2, Activity } from "lucide-react";
import { toast } from "sonner";

function Markdown({ text }) {
  // very lightweight — turn **bold** and line breaks
  const html = (text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\n/g, "<br/>");
  return <div className="prose-sam" dangerouslySetInnerHTML={{ __html: html }} />;
}

export default function Chat() {
  const [sessions, setSessions] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const scrollRef = useRef(null);

  const loadSessions = async () => {
    const { data } = await api.get("/chat/sessions");
    setSessions(data);
    if (!activeId && data.length > 0) {
      setActiveId(data[0].id);
    }
  };

  const loadMessages = async (sid) => {
    if (!sid) return setMessages([]);
    const { data } = await api.get(`/chat/sessions/${sid}/messages`);
    setMessages(data);
  };

  useEffect(() => {
    loadSessions();
  }, []);

  useEffect(() => {
    loadMessages(activeId);
  }, [activeId]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, sending]);

  const newSession = async () => {
    const { data } = await api.post("/chat/sessions");
    setSessions((s) => [data, ...s]);
    setActiveId(data.id);
  };

  const deleteSession = async (sid) => {
    if (!window.confirm("Delete this chat?")) return;
    await api.delete(`/chat/sessions/${sid}`);
    setSessions((s) => s.filter((x) => x.id !== sid));
    if (activeId === sid) setActiveId(null);
  };

  const send = async () => {
    const text = input.trim();
    if (!text) return;
    let sid = activeId;
    if (!sid) {
      const { data } = await api.post("/chat/sessions");
      sid = data.id;
      setActiveId(sid);
      setSessions((s) => [data, ...s]);
    }
    setInput("");
    setMessages((m) => [...m, { id: "tmp-u", role: "user", content: text, created_at: new Date().toISOString() }]);
    setSending(true);
    try {
      const { data } = await api.post(`/chat/sessions/${sid}/messages`, { content: text });
      setMessages((m) => [...m.filter((x) => x.id !== "tmp-u"), data.user_message, data.assistant_message]);
      loadSessions();
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Gemini error");
      setMessages((m) => m.filter((x) => x.id !== "tmp-u"));
    } finally {
      setSending(false);
    }
  };

  const saveAsIdea = async (content) => {
    try {
      await api.post("/ideas", { content, source: "chat" });
      toast.success("Saved to Ideas");
    } catch {
      toast.error("Failed to save");
    }
  };

  const starters = [
    "I want to write a LinkedIn post about why Kuramoto dynamics feel more brain-native than attention.",
    "Plan me 4 posts for next week — 2 entrepreneurship, 2 brain-native AI.",
    "Turn these notes into a newsletter episode: 'sparse representations are not just efficiency, they're how you avoid interference during learning…'",
  ];

  return (
    <div className="h-screen flex">
      {/* sessions rail */}
      <div className="w-60 border-r border-[#1d1d22] bg-[#030303] flex flex-col" data-testid="chat-sessions">
        <div className="p-3 border-b border-[#1d1d22] flex items-center justify-between">
          <div className="mono text-[11px] tracking-widest text-[#6b7280]">SESSIONS</div>
          <button
            onClick={newSession}
            data-testid="chat-new-session-button"
            className="btn-sam-ghost px-2 py-1 text-[11px] mono flex items-center gap-1"
          >
            <Plus size={12} /> NEW
          </button>
        </div>
        <div className="flex-1 overflow-y-auto">
          {sessions.length === 0 && (
            <div className="p-4 text-xs text-[#6b7280] mono">No sessions yet. Start one.</div>
          )}
          {sessions.map((s) => (
            <div
              key={s.id}
              data-testid={`chat-session-${s.id}`}
              onClick={() => setActiveId(s.id)}
              className={`px-3 py-2 border-l-2 cursor-pointer group ${activeId === s.id ? "border-[#00b3ff] bg-[#00131d]" : "border-transparent hover:bg-[#080808]"}`}
            >
              <div className="text-sm truncate">{s.title}</div>
              <div className="flex items-center justify-between mt-0.5">
                <div className="mono text-[10px] text-[#6b7280] truncate">{new Date(s.updated_at).toLocaleString()}</div>
                <button
                  onClick={(e) => { e.stopPropagation(); deleteSession(s.id); }}
                  data-testid={`chat-delete-session-${s.id}`}
                  className="opacity-0 group-hover:opacity-100 text-[#6b7280] hover:text-[#ff5c5c]"
                >
                  <Trash2 size={12} />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* main chat */}
      <div className="flex-1 flex flex-col" data-testid="chat-main">
        <div className="border-b border-[#1d1d22] p-4 flex items-center justify-between">
          <div>
            <div className="mono text-[10px] tracking-widest text-[#6b7280]">CHAT WITH SAM</div>
            <div className="editorial text-2xl">The anti-attention assistant</div>
          </div>
          <div className="flex items-center gap-2 mono text-[10px] text-[#6b7280]">
            <Activity size={12} className="text-[#00b3ff]" />
            GEMINI-2.5-PRO
          </div>
        </div>

        <div ref={scrollRef} className="flex-1 overflow-y-auto p-6 space-y-4" data-testid="chat-messages">
          {messages.length === 0 && !sending && (
            <div className="max-w-2xl mx-auto mt-12">
              <div className="editorial text-3xl leading-snug mb-4">
                Hey. I'm Sam.
              </div>
              <p className="text-[#9ca3af] mb-6">
                I'm your brain-native, anti-LLM-narrative chief of staff. Dump your messiest thoughts here — I'll
                turn them into LinkedIn posts, <em>newsletter</em> episodes, and a rolling calendar. I ask questions
                before I write.
              </p>
              <div className="grid gap-2">
                {starters.map((s, i) => (
                  <button
                    key={i}
                    data-testid={`chat-starter-${i}`}
                    onClick={() => setInput(s)}
                    className="text-left p-3 border border-[#1d1d22] hover:border-[#00b3ff] text-sm transition-colors"
                  >
                    <span className="mono text-[10px] text-[#6b7280] mr-2">{String(i + 1).padStart(2, "0")}</span>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                data-testid={`chat-msg-${m.role}`}
                className={`max-w-3xl p-4 ${m.role === "user" ? "bubble-user" : "bubble-sam"} group relative`}
              >
                <div className="mono text-[10px] text-[#6b7280] mb-1 tracking-widest">
                  {m.role === "user" ? "YOU" : "SAM"}
                </div>
                <Markdown text={m.content} />
                {m.role === "assistant" && (
                  <button
                    onClick={() => saveAsIdea(m.content)}
                    data-testid="chat-save-idea-button"
                    className="opacity-0 group-hover:opacity-100 absolute -bottom-3 right-3 text-[10px] mono bg-black border border-[#1d1d22] px-2 py-0.5 hover:border-[#00b3ff] hover:text-[#00b3ff]"
                  >
                    + SAVE AS IDEA
                  </button>
                )}
              </div>
            </div>
          ))}

          {sending && (
            <div className="flex justify-start">
              <div className="bubble-sam p-4">
                <div className="mono text-[10px] text-[#6b7280] mb-2 tracking-widest">SAM</div>
                <div className="flex items-end" data-testid="chat-loading">
                  <span className="osc-dot" /><span className="osc-dot" /><span className="osc-dot" /><span className="osc-dot" /><span className="osc-dot" />
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="border-t border-[#1d1d22] p-4">
          <div className="flex gap-2 items-end">
            <textarea
              data-testid="chat-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              placeholder="Talk to Sam — paste notes, ideas, screenshots of thoughts…"
              rows={2}
              className="flex-1 bg-black border border-[#1d1d22] focus:border-[#00b3ff] p-3 text-sm resize-none mono"
            />
            <button
              onClick={send}
              disabled={sending || !input.trim()}
              data-testid="chat-send-button"
              className="btn-sam-primary px-4 py-3 flex items-center gap-2 mono text-[11px] tracking-widest uppercase"
            >
              <Send size={14} /> SEND
            </button>
          </div>
          <div className="mono text-[10px] text-[#6b7280] mt-2">
            Enter to send · Shift+Enter for newline · Sam remembers this whole session.
          </div>
        </div>
      </div>
    </div>
  );
}
