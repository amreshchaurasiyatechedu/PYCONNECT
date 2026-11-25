import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Bell, Compass, DoorOpen, Hash, LogOut, MessageCircle, Plus, Search, Settings,
  Settings2, Share2, ShieldAlert, ShieldCheck, Trash2, UserPlus, Users, X,
} from "lucide-react";
import { Link, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import api, { clearRefreshSessionHint, initializeCsrf } from "../api/client.js";
import { useAuthStore } from "../store/auth.js";
import {
  CommunityInvitations,
  CommunityMembersModal,
  CommunitySettingsModal,
  InviteMembersModal,
  ShareCommunityModal,
} from "./CommunityDialogs.jsx";

const tabs = [
  { to: "/", label: "Overview", icon: Compass },
  { to: "/people", label: "People", icon: Users },
  { to: "/inbox", label: "Messages", icon: MessageCircle },
  { to: "/communities", label: "Communities", icon: Hash },
  { to: "/notifications", label: "Notifications", icon: Bell },
  { to: "/profile", label: "Profile", icon: Settings2 },
];

export default function Workspace() {
  const location = useLocation();
  const navigate = useNavigate();
  const reduceMotion = useReducedMotion();
  const profile = useAuthStore((state) => state.profile);
  const clearSession = useAuthStore((state) => state.clearSession);
  const active = tabs.find((tab) => tab.to === location.pathname)?.label || "Messages";

  async function signOut() {
    try {
      await initializeCsrf();
      await api.post("/auth/logout/");
    } finally {
      clearRefreshSessionHint();
      clearSession();
      navigate("/login");
    }
  }

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <div className="mx-auto flex min-h-screen max-w-[1500px]">
        <aside className="fixed inset-y-0 z-30 hidden w-64 flex-col border-r border-line bg-canvas px-5 py-7 lg:flex">
          <Link to="/" className="mb-10 flex items-center gap-3 px-2">
            <div className="grid h-10 w-10 place-items-center rounded-xl bg-brand text-ink"><ShieldCheck size={21} /></div>
            <div><p className="text-lg font-bold tracking-tight">PyConnect</p><p className="text-[11px] text-muted">Find your people</p></div>
          </Link>
          <nav aria-label="Main navigation" className="space-y-1">
            {tabs.map(({ to, label, icon: Icon }) => (
              <Link key={to} to={to} className={`nav-link ${active === label ? "nav-link-active" : ""}`}>
                <Icon size={18} strokeWidth={1.8} /><span>{label}</span>
                {label === "Notifications" && <span className="ml-auto h-2 w-2 rounded-full bg-brand" />}
              </Link>
            ))}
          </nav>
          <div className="mt-auto rounded-2xl bg-warm p-4">
            <div className="mb-2 flex items-center gap-2 text-sm font-semibold"><ShieldAlert size={16} className="text-ink" /> Your space, your rules</div>
            <p className="text-xs leading-5 text-muted">Block or report people whenever something feels wrong.</p>
            <Link to="/profile#privacy" className="mt-3 inline-block text-xs font-semibold text-brand-dark">Review privacy settings →</Link>
          </div>
          <button onClick={signOut} className="mt-5 flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-muted hover:bg-warm/30 hover:text-ink">
            <LogOut size={18} /> Sign out
          </button>
        </aside>

        <main className="min-w-0 flex-1 pb-24 lg:ml-64 lg:pb-8">
          <header className="sticky top-0 z-20 flex h-[76px] items-center justify-between border-b border-line bg-canvas/90 px-5 backdrop-blur-md sm:px-8">
            <div>
              <p className="text-xs font-medium text-muted">YOUR PYCONNECT</p>
              <h1 className="mt-0.5 text-lg font-semibold">{active}</h1>
            </div>
            <div className="flex items-center gap-3">
              <div className="hidden text-right sm:block"><p className="text-sm font-semibold">{profile?.display_name || profile?.username}</p><p className="text-xs text-muted">@{profile?.username}</p></div>
              <Avatar name={profile?.display_name || profile?.username} />
              <button onClick={signOut} className="icon-btn lg:hidden" aria-label="Sign out"><LogOut size={18} /></button>
            </div>
          </header>
          <div className="mx-auto max-w-6xl px-5 py-7 sm:px-8 sm:py-9">
            <motion.div
              key={location.pathname}
              initial={reduceMotion ? false : { opacity: 0, y: 7 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: reduceMotion ? 0 : .2, ease: "easeOut" }}
            >
              <Routes>
                <Route index element={<Overview profile={profile} />} />
                <Route path="people" element={<People />} />
                <Route path="inbox" element={<Inbox />} />
                <Route path="communities" element={<Communities />} />
                <Route path="notifications" element={<Notifications />} />
                <Route path="profile" element={<Profile />} />
                <Route path="*" element={<Overview profile={profile} />} />
              </Routes>
            </motion.div>
          </div>
        </main>
      </div>
      <nav aria-label="Mobile navigation" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-6 border-t border-line bg-white/95 px-2 py-2 backdrop-blur lg:hidden">
        {tabs.map(({ to, label, icon: Icon }) => (
          <Link key={to} to={to} aria-label={label} className={`flex flex-col items-center gap-1 rounded-xl py-1.5 text-[10px] ${active === label ? "text-brand-dark" : "text-muted"}`}>
            <Icon size={19} /><span>{label.split(" ")[0]}</span>
          </Link>
        ))}
      </nav>
    </div>
  );
}

function Overview({ profile }) {
  const reduceMotion = useReducedMotion();
  return (
    <div className="space-y-7">
      <motion.section
        initial={reduceMotion ? false : { opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: reduceMotion ? 0 : .32, ease: "easeOut" }}
        className="relative overflow-hidden rounded-[2rem] bg-ink px-7 py-9 text-white sm:px-10 sm:py-11"
      >
        <div className="absolute -right-10 -top-20 h-72 w-72 rounded-full border border-white/10" />
        <div className="absolute -right-2 -top-12 h-56 w-56 rounded-full border border-white/10" />
        <p className="text-sm font-medium text-white/75">A good place to start</p>
        <h2 className="mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">Welcome to your corner of the internet, {profile?.display_name || profile?.username}.</h2>
        <p className="mt-4 max-w-lg text-sm leading-6 text-white/75">Meet people who share your interests, join a community, or start a conversation with someone you know.</p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Link to="/people" className="rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-ink hover:bg-lavender">Find people</Link>
          <Link to="/communities" className="rounded-xl border border-white/25 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/10">Explore communities</Link>
        </div>
      </motion.section>
      <div className="grid gap-5 md:grid-cols-3">
        <StatCard index={0} icon={Users} title="Find your circle" text="Discover people and send a connection request." to="/people" action="Browse people" />
        <StatCard index={1} icon={MessageCircle} title="Keep in touch" text="Private conversations stay between their participants." to="/inbox" action="Open messages" />
        <StatCard index={2} icon={ShieldCheck} title="Feel in control" text="Manage your profile visibility and safety tools." to="/profile#privacy" action="Manage privacy" />
      </div>
      <SafetyNote />
    </div>
  );
}

function StatCard({ index, icon: Icon, title, text, to, action }) {
  const reduceMotion = useReducedMotion();
  return <motion.section initial={reduceMotion ? false : { opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reduceMotion ? 0 : .28, delay: reduceMotion ? 0 : index * .07 }} whileHover={reduceMotion ? undefined : { y: -3 }} className="rounded-2xl border border-line bg-white p-5 shadow-sm transition-shadow hover:shadow-soft"><div className="mb-4 grid h-10 w-10 place-items-center rounded-xl bg-lavender text-ink"><Icon size={19} /></div><h3 className="font-semibold">{title}</h3><p className="mt-1 text-sm leading-6 text-muted">{text}</p><Link to={to} className="mt-4 inline-block text-sm font-semibold text-brand-dark">{action} →</Link></motion.section>;
}

function People() {
  const username = useAuthStore((state) => state.profile?.username);
  const [query, setQuery] = useState("");
  const [users, setUsers] = useState([]);
  const [connections, setConnections] = useState([]);
  const [blocked, setBlocked] = useState([]);
  const [error, setError] = useState("");
  const [reporting, setReporting] = useState(null);
  const [reportCategory, setReportCategory] = useState("other");
  const [reportDetails, setReportDetails] = useState("");

  const loadPeople = useCallback(async () => {
    try {
      setError("");
      const [people, requests, blocks] = await Promise.all([
        api.get("/social/users/", { params: { q: query } }),
        api.get("/social/connections/"),
        api.get("/social/blocks/"),
      ]);
      setUsers(people.data);
      setConnections(requests.data);
      setBlocked(blocks.data);
    } catch {
      setError("People could not be loaded. Please try again.");
    }
  }, [query]);

  useEffect(() => { loadPeople(); }, [loadPeople]);

  async function sendRequest(id) {
    try {
      await api.post("/social/connections/", { recipient_id: id });
      await loadPeople();
    } catch (error) {
      setError(error.response?.data?.recipient_id?.[0] || "Connection request could not be sent.");
    }
  }

  async function respond(id, action) {
    await api.post(`/social/connections/${id}/respond/`, { action });
    await loadPeople();
  }

  async function block(user) {
    if (!window.confirm(`Block @${user.username}? They will no longer be able to start a conversation with you.`)) return;
    await api.post("/social/blocks/", { user_id: user.id });
    await loadPeople();
  }

  async function reportUser(event) {
    event.preventDefault();
    try {
      await api.post("/social/reports/", { reported_user_id: reporting.id, category: reportCategory, details: reportDetails });
      setReporting(null);
      setReportDetails("");
    } catch {
      setError("Your report could not be submitted. Please try again.");
    }
  }

  const incoming = connections.filter((item) => item.status === "pending" && item.recipient?.username === username);
  const requestFor = (person) => connections.find((item) =>
    item.status === "pending" &&
    ((item.sender?.id === person.id) || (item.recipient?.id === person.id))
  );

  return (
    <div className="space-y-7">
      <PageIntro eyebrow="YOUR CIRCLE" title="People make the place." subtitle="Find someone new, or make it easier to reconnect." />
      <div className="relative max-w-xl"><Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-muted" /><input value={query} onChange={(event) => setQuery(event.target.value)} className="input pl-11" placeholder="Search by name or username" aria-label="Search people" /></div>
      {error && <ErrorBanner>{error}</ErrorBanner>}
      {incoming.length > 0 && <section className="panel"><h3 className="mb-4 font-semibold">Connection requests</h3><div className="space-y-3">{incoming.map((item) => <div key={item.id} className="flex items-center justify-between gap-3"><Person person={item.sender} /><div className="flex gap-2"><button onClick={() => respond(item.id, "accept")} className="btn-primary !px-3 !py-2">Accept</button><button onClick={() => respond(item.id, "decline")} className="btn-secondary !px-3 !py-2">Decline</button></div></div>)}</div></section>}
      <section>
        <div className="mb-4 flex items-end justify-between"><div><h3 className="text-lg font-semibold">People to know</h3><p className="mt-1 text-sm text-muted">Only profile details shared by the person are shown.</p></div><span className="text-xs text-muted">{users.length} people</span></div>
        {users.length ? <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{users.map((person) => {
          const ownRequest = connections.find((item) => item.sender?.id === person.id || item.recipient?.id === person.id);
          const relation = ownRequest?.status === "accepted" ? "Connected" : ownRequest?.status === "pending" ? (ownRequest.sender?.id === person.id ? "Requested you" : "Request sent") : "";
          const isIncoming = ownRequest?.status === "pending" && ownRequest.sender?.id === person.id;
          if (blocked.some((item) => item.id === person.id)) return null;
          return <article key={person.id} className="rounded-2xl border border-line bg-white p-5 shadow-sm"><div className="flex items-start gap-3"><Avatar name={person.display_name || person.username} /><div className="min-w-0 flex-1"><h4 className="truncate font-semibold">{person.display_name || person.username}</h4><p className="text-sm text-muted">@{person.username}</p></div><SafetyMenu onBlock={() => block(person)} onReport={() => setReporting(person)} /></div><p className="mt-4 min-h-10 text-sm leading-5 text-muted">{person.bio || "A new face in the PyConnect community."}</p><div className="mt-4 flex items-center justify-between"><span className="text-xs font-medium text-brand-dark">{relation}</span>{isIncoming ? <button onClick={() => respond(ownRequest.id, "accept")} className="btn-primary !px-3 !py-2">Accept</button> : !ownRequest ? <button onClick={() => sendRequest(person.id)} className="btn-primary !px-3 !py-2">Connect</button> : null}</div></article>;
        })}</div> : <EmptyState title="No people found" text="Try another search. People can choose to keep their profiles private." /> }
      </section>
      <AnimatePresence>{reporting && <Modal title={`Report @${reporting.username}`} onClose={() => setReporting(null)}><form className="space-y-4" onSubmit={reportUser}><label className="block text-sm font-medium">What happened?<select className="input mt-2" value={reportCategory} onChange={(event) => setReportCategory(event.target.value)}><option value="harassment">Harassment</option><option value="spam">Spam</option><option value="impersonation">Impersonation</option><option value="other">Something else</option></select></label><label className="block text-sm font-medium">Details (optional)<textarea className="input mt-2 min-h-28 resize-y" maxLength={1000} value={reportDetails} onChange={(event) => setReportDetails(event.target.value)} /></label><div className="flex justify-end gap-2"><button type="button" className="btn-secondary" onClick={() => setReporting(null)}>Cancel</button><button className="btn-primary">Send report</button></div></form></Modal>}</AnimatePresence>
    </div>
  );
}

function Inbox() {
  const reduceMotion = useReducedMotion();
  const [conversations, setConversations] = useState([]);
  const [selected, setSelected] = useState(null);
  const [messages, setMessages] = useState([]);
  const [otherTyping, setOtherTyping] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [people, setPeople] = useState([]);
  const [query, setQuery] = useState("");
  const socketRef = useRef(null);
  const bottomRef = useRef(null);
  const localTypingTimeoutRef = useRef(null);
  const remoteTypingTimeoutRef = useRef(null);
  const typingSentRef = useRef(false);

  const sendTypingStatus = useCallback((isTyping) => {
    const socket = socketRef.current;
    if (socket?.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: "typing", is_typing: isTyping }));
      return true;
    }
    return false;
  }, []);

  function updateDraft(event) {
    const nextDraft = event.target.value;
    setDraft(nextDraft);
    window.clearTimeout(localTypingTimeoutRef.current);
    if (nextDraft.trim()) {
      if (!typingSentRef.current && sendTypingStatus(true)) typingSentRef.current = true;
      localTypingTimeoutRef.current = window.setTimeout(() => {
        sendTypingStatus(false);
        typingSentRef.current = false;
      }, 1600);
    } else if (typingSentRef.current) {
      sendTypingStatus(false);
      typingSentRef.current = false;
    }
  }

  const loadConversations = useCallback(async () => {
    try {
      const { data } = await api.get("/messages/conversations/");
      setConversations(data);
    } catch {
      setError("Conversations could not be loaded.");
    }
  }, []);

  useEffect(() => { loadConversations(); }, [loadConversations]);
  useEffect(() => {
    if (query.trim().length < 2) { setPeople([]); return; }
    const timer = setTimeout(() => api.get("/social/users/", { params: { q: query } }).then(({ data }) => setPeople(data)).catch(() => setPeople([])), 250);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    let active = true;
    setOtherTyping(false);
    if (!selected) return () => { active = false; };
    api.get(`/messages/conversations/${selected.id}/messages/`).then(({ data }) => { if (active) setMessages(data); }).catch(() => setError("Messages could not be loaded."));
    let socket;
    api.post("/messages/websocket-ticket/").then(({ data }) => {
      if (!active) return;
      const base = import.meta.env.VITE_WS_URL || `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;
      socket = new WebSocket(`${base}/ws/conversations/${selected.id}/?ticket=${encodeURIComponent(data.ticket)}`);
      socketRef.current = socket;
      socket.onmessage = (event) => {
        const payload = JSON.parse(event.data);
        if (payload.type === "message") setMessages((current) => [...current.filter((message) => message.id !== payload.message.id), payload.message]);
        if (payload.type === "typing") {
          window.clearTimeout(remoteTypingTimeoutRef.current);
          setOtherTyping(payload.is_typing);
          if (payload.is_typing) {
            remoteTypingTimeoutRef.current = window.setTimeout(() => setOtherTyping(false), 3500);
          }
        }
      };
      socket.onerror = () => setError("Live updates are unavailable; you can still send messages.");
    }).catch(() => {});
    return () => {
      active = false;
      window.clearTimeout(localTypingTimeoutRef.current);
      window.clearTimeout(remoteTypingTimeoutRef.current);
      sendTypingStatus(false);
      typingSentRef.current = false;
      socket?.close();
      socketRef.current = null;
    };
  }, [selected, sendTypingStatus]);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  async function openConversation(user) {
    try {
      const { data } = await api.post("/messages/conversations/", { user_id: user.id });
      await loadConversations();
      setSelected(data);
      setQuery("");
      setPeople([]);
    } catch (error) {
      setError(error.response?.data?.detail || "Connect with this person before messaging.");
    }
  }

  async function sendMessage(event) {
    event.preventDefault();
    const content = draft.trim();
    if (!selected || !content) return;
    window.clearTimeout(localTypingTimeoutRef.current);
    if (typingSentRef.current) sendTypingStatus(false);
    typingSentRef.current = false;
    setDraft("");
    try {
      const { data } = await api.post(`/messages/conversations/${selected.id}/messages/`, { content });
      setMessages((current) => [...current.filter((message) => message.id !== data.id), data]);
      await loadConversations();
    } catch {
      setDraft(content);
      setError("Message could not be sent. Check that the conversation is still available.");
    }
  }

  return (
    <div className="space-y-7">
      <PageIntro eyebrow="YOUR INBOX" title="A little more personal." subtitle="Private conversations are only visible to their participants." />
      <div className="grid min-h-[520px] overflow-hidden rounded-3xl border border-line bg-white shadow-sm md:grid-cols-[310px_1fr]">
        <aside className="border-b border-line md:border-b-0 md:border-r">
          <div className="border-b border-line p-4"><div className="relative"><Search className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" size={16} /><input className="input !py-2 !pl-9 !text-sm" placeholder="Start a conversation" value={query} onChange={(event) => setQuery(event.target.value)} aria-label="Find someone to message" /></div>
            {people.length > 0 && <div className="mt-2 max-h-40 overflow-auto rounded-xl border border-line bg-white">{people.map((person) => <button key={person.id} onClick={() => openConversation(person)} className="flex w-full items-center gap-2 p-2 text-left text-sm hover:bg-canvas"><Avatar name={person.display_name || person.username} small /><span>{person.display_name || person.username}</span></button>)}</div>}
          </div>
          <div className="max-h-[380px] overflow-auto">
            {conversations.map((conversation) => <button key={conversation.id} onClick={() => setSelected(conversation)} className={`flex w-full items-center gap-3 border-b border-line px-4 py-4 text-left hover:bg-canvas ${selected?.id === conversation.id ? "bg-lavender" : ""}`}><Avatar name={conversation.other_user.display_name || conversation.other_user.username} /><span className="min-w-0"><span className="block truncate text-sm font-semibold">{conversation.other_user.display_name || conversation.other_user.username}</span><span className="block truncate text-xs text-muted">{conversation.last_message?.content || "Start a conversation"}</span></span></button>)}
            {!conversations.length && <p className="px-5 py-8 text-sm leading-6 text-muted">No conversations yet. Connect with someone first to send a message.</p>}
          </div>
        </aside>
        <section className="flex min-h-[420px] min-w-0 flex-col">
          {selected ? <>
            <div className="flex items-center gap-3 border-b border-line px-5 py-4"><Avatar name={selected.other_user.display_name || selected.other_user.username} /><div><p className="text-sm font-semibold">{selected.other_user.display_name || selected.other_user.username}</p><p className="text-xs text-muted">@{selected.other_user.username}</p></div></div>
            <div className="flex-1 space-y-3 overflow-y-auto p-5">
              {messages.map((message, index) => <motion.div key={message.id} initial={reduceMotion || index < messages.length - 1 ? false : { opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reduceMotion ? 0 : .18 }} className={`flex ${message.sender_username === useAuthStore.getState().profile?.username ? "justify-end" : "justify-start"}`}><div className={`max-w-[82%] rounded-2xl px-4 py-2.5 text-sm leading-5 ${message.sender_username === useAuthStore.getState().profile?.username ? "rounded-br-md bg-brand text-ink" : "rounded-bl-md bg-canvas text-ink"}`}>{message.content}<p className={`mt-1 text-[10px] ${message.sender_username === useAuthStore.getState().profile?.username ? "text-ink/70" : "text-muted"}`}>{new Date(message.created_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}</p></div></motion.div>)}
              {!messages.length && <p className="pt-10 text-center text-sm text-muted">Say hello to start the conversation.</p>}
              <AnimatePresence initial={false}>
                {otherTyping && <motion.div key="typing-indicator" initial={reduceMotion ? false : { opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={reduceMotion ? undefined : { opacity: 0, y: -3 }} transition={{ duration: reduceMotion ? 0 : .16 }} role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-muted">
                  <span>{selected.other_user.display_name || selected.other_user.username} is typing</span>
                  <span className="typing-dots" aria-hidden="true"><i /><i /><i /></span>
                </motion.div>}
              </AnimatePresence>
              <div ref={bottomRef} />
            </div>
            {error && <p role="status" className="px-5 text-xs text-ink">{error}</p>}
            <form onSubmit={sendMessage} className="flex gap-2 border-t border-line p-4"><input className="input !py-2.5" maxLength={4000} value={draft} onChange={updateDraft} placeholder="Write a message..." aria-label="Write a message" /><button className="btn-primary shrink-0" disabled={!draft.trim()}>Send</button></form>
          </> : <div className="grid flex-1 place-items-center p-8 text-center"><div><div className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-lavender text-ink"><MessageCircle size={25} /></div><h3 className="mt-4 font-semibold">Choose a conversation</h3><p className="mt-1 max-w-xs text-sm leading-6 text-muted">Your private messages will show up here.</p></div></div>}
        </section>
      </div>
      <SafetyNote />
    </div>
  );
}

function Communities() {
  const reduceMotion = useReducedMotion();
  const location = useLocation();
  const navigate = useNavigate();
  const [communities, setCommunities] = useState([]);
  const [myCommunities, setMyCommunities] = useState([]);
  const [invitations, setInvitations] = useState([]);
  const [active, setActive] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [showCreate, setShowCreate] = useState(false);
  const [showInvite, setShowInvite] = useState(false);
  const [showShare, setShowShare] = useState(false);
  const [showMembers, setShowMembers] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [slug, setSlug] = useState("");
  const [visibility, setVisibility] = useState("public");
  const [socket, setSocket] = useState(null);
  const bottomRef = useRef(null);
  const inviteHandled = useRef(false);

  const load = useCallback(async () => {
    try {
      const [all, mine, incoming] = await Promise.all([
        api.get("/communities/"),
        api.get("/communities/mine/"),
        api.get("/communities/invitations/"),
      ]);
      const mineList = mine.data.map((membership) => membership.community);
      setCommunities(all.data);
      setMyCommunities(mineList);
      setInvitations(incoming.data.results || incoming.data);
      const requestedSlug = new URLSearchParams(location.search).get("community");
      if (requestedSlug) {
        const sharedCommunity = [...mineList, ...all.data].find((item) => item.slug === requestedSlug);
        if (sharedCommunity) setActive(sharedCommunity);
        navigate(location.pathname, { replace: true });
      }
    } catch {
      setError("Communities could not be loaded.");
    }
  }, [location.pathname, location.search, navigate]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const token = new URLSearchParams(location.hash.slice(1)).get("invite");
    if (!token || inviteHandled.current) return;
    inviteHandled.current = true;
    navigate(`${location.pathname}${location.search}`, { replace: true });
    api.post("/communities/invitations/share/accept/", { token })
      .then(({ data }) => {
        setActive(data);
        setError("");
        return load();
      })
      .catch((requestError) => {
        setError(requestError.response?.data?.detail || "This community invitation is invalid or has expired.");
      });
  }, [location.hash, location.pathname, location.search, load, navigate]);
  useEffect(() => {
    let currentSocket;
    let activeEffect = true;
    if (!active || !active.is_member) {
      setMessages([]);
      return () => { activeEffect = false; };
    }
    setMessages([]);
    api.get(`/communities/${active.id}/messages/`).then(({ data }) => { if (activeEffect) setMessages(data.slice().reverse()); }).catch(() => setError("Join this community to view its conversation."));
    api.post("/messages/websocket-ticket/").then(({ data }) => {
      if (!activeEffect) return;
      const base = import.meta.env.VITE_WS_URL || `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;
      currentSocket = new WebSocket(`${base}/ws/communities/${active.id}/?ticket=${encodeURIComponent(data.ticket)}`);
      setSocket(currentSocket);
      currentSocket.onmessage = (event) => {
        const payload = JSON.parse(event.data);
        if (payload.type === "message") setMessages((current) => [...current, payload.message]);
      };
    }).catch(() => {});
    return () => { activeEffect = false; currentSocket?.close(); setSocket(null); };
  }, [active]);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  async function join(community) {
    try {
      const { data } = await api.post(`/communities/${community.id}/join/`);
      setActive(data);
      await load();
    } catch {
      setError("This community could not be joined. Private communities require an invitation.");
    }
  }

  async function leaveCommunity() {
    if (!active || active.is_owner) return;
    try {
      await api.delete(`/communities/${active.id}/join/`);
      setActive(null);
      setMessages([]);
      await load();
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "You could not leave this community.");
    }
  }

  async function createCommunity(event) {
    event.preventDefault();
    try {
      const { data } = await api.post("/communities/", { name, description, slug, visibility });
      setShowCreate(false);
      setName(""); setSlug(""); setDescription("");
      await load();
      setActive(data);
    } catch (error) {
      setError(error.response?.data?.slug?.[0] || error.response?.data?.name?.[0] || error.response?.data?.detail || "Community could not be created.");
    }
  }

  async function acceptInvitation(invitation) {
    try {
      const { data } = await api.post(`/communities/invitations/${invitation.id}/accept/`);
      setActive(data);
      setInvitations((current) => current.filter((item) => item.id !== invitation.id));
      setError("");
      await load();
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "This invitation could not be accepted.");
    }
  }

  async function declineInvitation(invitation) {
    try {
      await api.post(`/communities/invitations/${invitation.id}/decline/`);
      setInvitations((current) => current.filter((item) => item.id !== invitation.id));
    } catch (requestError) {
      setError(requestError.response?.data?.detail || "This invitation could not be declined.");
    }
  }

  async function refreshActive(community) {
    if (community?.id) setActive(community);
    await load();
  }

  async function deleteCommunity() {
    if (!active?.is_owner || !window.confirm(`Delete "${active.name}" and its conversation? This cannot be undone.`)) return;
    try {
      await api.delete(`/communities/${active.id}/`);
      setActive(null);
      setMessages([]);
      await load();
    } catch {
      setError("Community could not be deleted.");
    }
  }

  async function sendGroupMessage(event) {
    event.preventDefault();
    const content = draft.trim();
    if (!content || !active) return;
    setDraft("");
    try {
      const { data } = await api.post(`/communities/${active.id}/messages/`, { content });
      setMessages((current) => [...current.filter((message) => message.id !== data.id), data]);
    } catch {
      setDraft(content);
      setError("Message could not be sent. Check that you are still a member.");
    }
  }

  return (
    <div className="space-y-7">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <PageIntro eyebrow="SHARED INTERESTS" title="Good things grow together." subtitle="Find your people around the things you care about." />
        <button onClick={() => setShowCreate(true)} className="btn-primary"><Plus size={17} /> Create a community</button>
      </div>
      {error && <ErrorBanner>{error}</ErrorBanner>}
      <CommunityInvitations invitations={invitations} onAccept={acceptInvitation} onDecline={declineInvitation} />
      <div className="grid gap-5 xl:grid-cols-[.8fr_1.2fr]">
        <section className="space-y-6">
          <div>
            <h3 className="mb-3 text-lg font-semibold">Your communities</h3>
            <div className="space-y-3">
              {myCommunities.map((community) => (
                <article key={community.id} className={`rounded-2xl border bg-white/80 p-4 ${active?.id === community.id ? "border-brand shadow-sm" : "border-line"}`}>
                  <div className="flex items-center gap-3">
                    <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-warm text-ink"><Hash size={18} /></div>
                    <div className="min-w-0 flex-1">
                      <h4 className="truncate text-sm font-semibold">{community.name}</h4>
                      <p className="text-xs text-muted">{community.member_count} members · {community.visibility} · {community.my_role || "member"}</p>
                    </div>
                    <button className="btn-secondary !px-3 !py-2" onClick={() => setActive(community)}>Open</button>
                  </div>
                  {community.description && <p className="mt-3 text-sm leading-5 text-muted">{community.description}</p>}
                </article>
              ))}
              {!myCommunities.length && <p className="rounded-2xl border border-dashed border-line bg-white/70 p-4 text-sm text-muted">Join a public community or accept an invitation to get started.</p>}
            </div>
          </div>
          <div>
            <h3 className="mb-3 text-lg font-semibold">Explore public communities</h3>
            <div className="space-y-3">
              {communities.filter((community) => !myCommunities.some((mine) => mine.id === community.id)).map((community) => (
                <article key={community.id} className="rounded-2xl border border-line bg-white/80 p-4">
                  <div className="flex items-center gap-3">
                    <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-lavender text-ink"><Hash size={18} /></div>
                    <div className="min-w-0 flex-1">
                      <h4 className="truncate text-sm font-semibold">{community.name}</h4>
                      <p className="text-xs text-muted">{community.member_count} members · public</p>
                    </div>
                    <button className="btn-primary !px-3 !py-2" onClick={() => join(community)}>Join</button>
                  </div>
                  {community.description && <p className="mt-3 text-sm leading-5 text-muted">{community.description}</p>}
                </article>
              ))}
              {!communities.length && <EmptyState title="A space for every interest" text="Create the first community and invite others to join." />}
            </div>
          </div>
        </section>
        <section className="flex min-h-[460px] flex-col overflow-hidden rounded-2xl border border-line bg-white">
          {active ? (
            <>
              <header className="border-b border-line bg-white/70 p-4 sm:p-5">
                <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                  <div className="flex min-w-0 items-center gap-3">
                    <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-warm text-ink"><Hash size={18} /></div>
                    <div className="min-w-0">
                      <h3 className="truncate font-semibold">{active.name}</h3>
                      <p className="text-xs text-muted">{active.member_count} members · {active.visibility} community</p>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {active.can_manage_members && (
                      <button className="btn-primary !px-3 !py-2 text-xs" onClick={() => setShowInvite(true)}><UserPlus size={15} /> Invite Members</button>
                    )}
                    {((active.visibility === "public" && active.is_member) || active.can_manage_members) && (
                      <button className="btn-secondary !px-3 !py-2 text-xs" onClick={() => setShowShare(true)}><Share2 size={15} /> Share Community</button>
                    )}
                    {active.visibility === "public" && !active.is_member && (
                      <button className="btn-primary !px-3 !py-2 text-xs" onClick={() => join(active)}><UserPlus size={15} /> Join Community</button>
                    )}
                    {active.is_member && (
                      <button className="btn-secondary !px-3 !py-2 text-xs" onClick={() => setShowMembers(true)}><Users size={15} /> View Members</button>
                    )}
                    {active.is_owner && (
                      <>
                        <button className="btn-secondary !px-3 !py-2 text-xs" onClick={() => setShowSettings(true)}><Settings size={15} /> Community Settings</button>
                        <button className="icon-btn text-ink hover:bg-warm" onClick={deleteCommunity} aria-label="Delete community"><Trash2 size={17} /></button>
                      </>
                    )}
                    {!active.is_owner && active.is_member && (
                      <button className="btn-secondary !px-3 !py-2 text-xs" onClick={leaveCommunity}><DoorOpen size={15} /> Leave</button>
                    )}
                  </div>
                </div>
              </header>
              {active.is_member ? (
                <>
                  <div className="flex-1 space-y-3 overflow-y-auto p-4">
                    {messages.map((message, index) => (
                  <motion.div
                    key={message.id}
                    initial={reduceMotion || index < messages.length - 1 ? false : { opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: reduceMotion ? 0 : 0.18 }}
                    className="rounded-xl bg-canvas p-3"
                  >
                    <p className="text-xs font-semibold text-brand-dark">{message.sender_username}</p>
                    <p className="mt-1 break-words text-sm">{message.content}</p>
                  </motion.div>
                ))}
                    {!messages.length && <p className="pt-12 text-center text-sm text-muted">Be the first to say hello.</p>}
                    <div ref={bottomRef} />
                  </div>
                  <form onSubmit={sendGroupMessage} className="flex gap-2 border-t border-line p-3">
                    <input className="input !py-2.5" maxLength={4000} value={draft} onChange={(event) => setDraft(event.target.value)} aria-label="Write a community message" placeholder="Share something with the group..." />
                    <button className="btn-primary !px-4" disabled={!draft.trim()}>Send</button>
                  </form>
                </>
              ) : (
                <div className="grid flex-1 place-items-center p-8 text-center">
                  <div>
                    <p className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-lavender text-ink"><Hash size={25} /></p>
                    <h3 className="mt-4 font-semibold">Join to take part</h3>
                    <p className="mt-1 max-w-xs text-sm leading-6 text-muted">Join this public community to view its member conversation.</p>
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="grid flex-1 place-items-center p-8 text-center">
              <div>
                <div className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-warm text-ink"><Hash size={25} /></div>
                <h3 className="mt-4 font-semibold">Pick a community</h3>
                <p className="mt-1 max-w-xs text-sm leading-6 text-muted">Open a community to manage members and join its conversation.</p>
              </div>
            </div>
          )}
        </section>
      </div>
      <AnimatePresence>
        {showCreate && (
          <Modal title="Create a community" onClose={() => setShowCreate(false)}>
            <form className="space-y-4" onSubmit={createCommunity}>
              <label className="block text-sm font-medium">Name<input required className="input mt-2" maxLength={80} value={name} onChange={(event) => setName(event.target.value)} /></label>
              <label className="block text-sm font-medium">Web address<input required className="input mt-2" maxLength={90} pattern="[\w]+(?:-[\w]+)*" value={slug} onChange={(event) => setSlug(event.target.value.toLowerCase())} placeholder="my-community" /><span className="mt-1 block text-xs text-muted">Letters, numbers, underscores, and hyphens.</span></label>
              <label className="block text-sm font-medium">What is it about?<textarea className="input mt-2 min-h-24 resize-y" maxLength={500} value={description} onChange={(event) => setDescription(event.target.value)} /></label>
              <label className="block text-sm font-medium">Visibility
                <select className="input mt-2" value={visibility} onChange={(event) => setVisibility(event.target.value)}>
                  <option value="public">Public — anyone can discover and join</option>
                  <option value="private">Private — invitation required</option>
                </select>
              </label>
              <p className="rounded-xl bg-lavender/60 p-3 text-xs leading-5 text-muted">Private communities are not listed publicly. You can invite members or create a one-time share link.</p>
              <div className="flex justify-end gap-2"><button type="button" className="btn-secondary" onClick={() => setShowCreate(false)}>Cancel</button><button className="btn-primary">Create</button></div>
            </form>
          </Modal>
        )}
        {showInvite && active && <InviteMembersModal community={active} onClose={() => setShowInvite(false)} />}
        {showShare && active && <ShareCommunityModal community={active} onClose={() => setShowShare(false)} />}
        {showMembers && active && (
          <CommunityMembersModal
            community={active}
            onClose={() => setShowMembers(false)}
            onChanged={refreshActive}
          />
        )}
        {showSettings && active && (
          <CommunitySettingsModal
            community={active}
            onClose={() => setShowSettings(false)}
            onSaved={refreshActive}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

function Notifications() {
  const reduceMotion = useReducedMotion();
  const [notifications, setNotifications] = useState([]);
  const [error, setError] = useState("");
  const load = useCallback(() => api.get("/notifications/").then(({ data }) => setNotifications(data)).catch(() => setError("Notifications could not be loaded.")), []);
  useEffect(() => { load(); }, [load]);
  async function markRead(id) {
    try {
      await api.post(`/notifications/${id}/read/`);
      setNotifications((items) => items.map((item) => item.id === id ? { ...item, read_at: new Date().toISOString() } : item));
    } catch {
      setError("Notification could not be updated.");
    }
  }
  return <div className="space-y-7"><PageIntro eyebrow="UPDATES" title="The things worth a look." subtitle="Connection requests and account activity, all in one place." />{error && <ErrorBanner>{error}</ErrorBanner>}<div className="space-y-3">{notifications.map((item, index) => <motion.article key={item.id} initial={reduceMotion ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: reduceMotion ? 0 : .22, delay: reduceMotion ? 0 : Math.min(index * .035, .21) }} whileHover={reduceMotion ? undefined : { y: -2 }} className={`flex items-start gap-4 rounded-2xl border p-5 ${item.read_at ? "border-line bg-white" : "border-[#F5B69E] bg-warm/20"}`}><div className="relative grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-lavender text-ink"><Bell size={18} />{!item.read_at && <motion.span initial={reduceMotion ? false : { scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", stiffness: 320, damping: 20 }} className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full border-2 border-white bg-brand" aria-hidden="true" />}</div><div className="flex-1"><p className="text-sm font-medium">{item.message}</p><p className="mt-1 text-xs text-muted">{new Date(item.created_at).toLocaleString()}</p></div>{!item.read_at && <button onClick={() => markRead(item.id)} className="text-xs font-semibold text-brand-dark">Mark read</button>}</motion.article>)}{!notifications.length && !error && <EmptyState title="You're all caught up" text="New activity will appear here." />}</div></div>;
}

function Profile() {
  const profile = useAuthStore((state) => state.profile);
  const setProfile = useAuthStore((state) => state.setProfile);
  const [form, setForm] = useState({ display_name: profile?.display_name || "", bio: profile?.bio || "", location: profile?.location || "", visibility: profile?.visibility || "public" });
  const [status, setStatus] = useState("");
  const [blocked, setBlocked] = useState([]);
  useEffect(() => { api.get("/social/blocks/").then(({ data }) => setBlocked(data)).catch(() => {}); }, []);
  async function save(event) {
    event.preventDefault();
    setStatus("");
    try {
      const { data } = await api.patch("/auth/me/", form);
      setProfile(data);
      setStatus("Profile updated.");
    } catch {
      setStatus("Profile could not be saved. Please try again.");
    }
  }
  async function unblock(person) {
    try {
      await api.delete(`/social/blocks/${person.id}/`);
      setBlocked((items) => items.filter((item) => item.id !== person.id));
    } catch {
      setStatus("User could not be unblocked.");
    }
  }
  return <div className="space-y-7"><PageIntro eyebrow="YOUR PROFILE" title="Make it yours." subtitle="Share a little or keep your profile limited. You can change this anytime." /><div className="grid gap-5 lg:grid-cols-[1fr_.8fr]"><form onSubmit={save} className="panel space-y-5"><div className="flex items-center gap-4 border-b border-line pb-5"><Avatar name={form.display_name || profile?.username} large /><div><h3 className="font-semibold">{form.display_name || profile?.username}</h3><p className="text-sm text-muted">@{profile?.username}</p></div></div><label className="block text-sm font-medium">Display name<input className="input mt-2" maxLength={80} value={form.display_name} onChange={(event) => setForm({ ...form, display_name: event.target.value })} /></label><label className="block text-sm font-medium">About you<textarea className="input mt-2 min-h-28 resize-y" maxLength={300} value={form.bio} onChange={(event) => setForm({ ...form, bio: event.target.value })} /><span className="mt-1 block text-right text-xs text-muted">{form.bio.length}/300</span></label><label className="block text-sm font-medium">Location<input className="input mt-2" maxLength={100} value={form.location} onChange={(event) => setForm({ ...form, location: event.target.value })} /></label><div id="privacy"><label className="block text-sm font-medium">Profile visibility<select className="input mt-2" value={form.visibility} onChange={(event) => setForm({ ...form, visibility: event.target.value })}><option value="public">Public — people can find my profile</option><option value="connections">Connections only</option><option value="private">Private — not shown in search</option></select></label><p className="mt-2 text-xs leading-5 text-muted">A private profile won't appear in people search. Existing connections can still see you in their connection list.</p></div>{status && <p role="status" className="text-sm text-brand-dark">{status}</p>}<button className="btn-primary">Save profile</button></form><section className="panel"><div className="mb-4 flex items-center gap-2"><ShieldAlert className="text-ink" size={18} /><h3 className="font-semibold">Blocked accounts</h3></div><p className="mb-5 text-sm leading-6 text-muted">Blocked people can't start conversations with you or appear in your people search.</p>{blocked.map((person) => <div key={person.id} className="flex items-center justify-between border-t border-line py-3"><span className="text-sm">@{person.username}</span><button onClick={() => unblock(person)} className="text-xs font-semibold text-brand-dark">Unblock</button></div>)}{!blocked.length && <p className="text-sm text-muted">No blocked accounts.</p>}</section></div></div>;
}

function SafetyNote() {
  return <aside className="flex gap-3 rounded-2xl border border-line bg-lavender/60 p-4 text-sm text-muted"><ShieldCheck className="mt-0.5 shrink-0 text-ink" size={18} /><p className="leading-6"><strong className="text-ink">A note on safety.</strong> Use block and report tools when needed. These controls can help, but cannot guarantee everyone's safety. Never share passwords or verification codes.</p></aside>;
}

function PageIntro({ eyebrow, title, subtitle }) {
  return <div><p className="text-xs font-semibold tracking-[.16em] text-brand-dark">{eyebrow}</p><h2 className="mt-2 text-3xl font-semibold tracking-tight">{title}</h2><p className="mt-2 max-w-2xl text-sm leading-6 text-muted">{subtitle}</p></div>;
}

function Person({ person }) {
  return <div className="flex items-center gap-3"><Avatar name={person?.display_name || person?.username} /><div><p className="text-sm font-semibold">{person?.display_name || person?.username}</p><p className="text-xs text-muted">@{person?.username}</p></div></div>;
}

function Avatar({ name = "P", small = false, large = false }) {
  const initials = useMemo(() => String(name || "P").split(/[\s_]+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase(), [name]);
  return <div aria-hidden="true" className={`grid shrink-0 place-items-center rounded-full bg-lavender font-semibold text-brand-dark ${large ? "h-16 w-16 text-lg" : small ? "h-8 w-8 text-[10px]" : "h-10 w-10 text-xs"}`}>{initials}</div>;
}

function SafetyMenu({ onBlock, onReport }) {
  return <details className="relative"><summary className="icon-btn cursor-pointer list-none" aria-label="Safety options"><ShieldAlert size={17} /></summary><div className="absolute right-0 z-10 mt-2 w-40 rounded-xl border border-line bg-white p-1 shadow-soft"><button onClick={onBlock} className="w-full rounded-lg px-3 py-2 text-left text-xs hover:bg-canvas">Block account</button><button onClick={onReport} className="w-full rounded-lg px-3 py-2 text-left text-xs hover:bg-canvas">Report account</button></div></details>;
}

function Modal({ title, onClose, children }) {
  const reduceMotion = useReducedMotion();
  return <motion.div initial={reduceMotion ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reduceMotion ? undefined : { opacity: 0 }} transition={{ duration: reduceMotion ? 0 : .16 }} className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-ink/40 p-4 backdrop-blur-sm" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}><motion.section initial={reduceMotion ? false : { y: 12, scale: .98 }} animate={{ y: 0, scale: 1 }} exit={reduceMotion ? undefined : { y: 6, opacity: 0 }} transition={{ duration: reduceMotion ? 0 : .18 }} className="max-h-[calc(100vh-2rem)] w-full max-w-lg overflow-y-auto rounded-3xl bg-white p-6 shadow-soft sm:p-8"><div className="mb-6 flex items-start justify-between"><h2 className="text-xl font-semibold">{title}</h2><button className="icon-btn" onClick={onClose} aria-label="Close dialog"><X size={18} /></button></div>{children}</motion.section></motion.div>;
}

function EmptyState({ title, text }) {
  return <div className="rounded-2xl border border-dashed border-line bg-white p-8 text-center"><h3 className="font-semibold">{title}</h3><p className="mx-auto mt-1 max-w-sm text-sm leading-6 text-muted">{text}</p></div>;
}

function ErrorBanner({ children }) {
  return <p role="alert" className="rounded-xl border border-warm bg-warm/20 px-4 py-3 text-sm text-ink">{children}</p>;
}
