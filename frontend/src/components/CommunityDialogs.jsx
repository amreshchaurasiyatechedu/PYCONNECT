import { useEffect, useMemo, useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import {
  ChevronLeft, ChevronRight, Copy, ExternalLink, Link2, Search, Shield,
  UserMinus, UserPlus, X,
} from "lucide-react";
import api from "../api/client.js";

function CommunityDialog({ title, onClose, children, wide = false }) {
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    function closeOnEscape(event) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [onClose]);

  return (
    <motion.div
      initial={reduceMotion ? false : { opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={reduceMotion ? undefined : { opacity: 0 }}
      className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-ink/40 p-3 backdrop-blur-sm sm:p-5"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <motion.section
        role="dialog"
        aria-modal="true"
        aria-label={title}
        initial={reduceMotion ? false : { y: 12, scale: 0.98 }}
        animate={{ y: 0, scale: 1 }}
        exit={reduceMotion ? undefined : { y: 6, opacity: 0 }}
        className={`max-h-[calc(100vh-1.5rem)] w-full overflow-y-auto rounded-3xl border border-white/70 bg-white/95 p-5 shadow-soft backdrop-blur-xl sm:max-h-[calc(100vh-2.5rem)] sm:p-7 ${wide ? "max-w-3xl" : "max-w-xl"}`}
      >
        <div className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold">{title}</h2>
            <div className="mt-2 h-1 w-16 rounded-full bg-brand" />
          </div>
          <button className="icon-btn" onClick={onClose} aria-label="Close dialog">
            <X size={18} />
          </button>
        </div>
        {children}
      </motion.section>
    </motion.div>
  );
}

function InitialAvatar({ name = "P" }) {
  const initials = useMemo(
    () => String(name || "P").split(/[\s_]+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase(),
    [name],
  );
  return (
    <div aria-hidden="true" className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-lavender text-sm font-semibold text-brand-dark">
      {initials}
    </div>
  );
}

function apiError(error, fallback) {
  return error.response?.data?.detail || error.response?.data?.invitee_id?.[0] || fallback;
}

export function InviteMembersModal({ community, onClose }) {
  const [query, setQuery] = useState("");
  const [candidates, setCandidates] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    const search = query.trim();
    if (search.length < 2) {
      setCandidates([]);
      setLoading(false);
      return () => { active = false; };
    }

    setLoading(true);
    const timeout = window.setTimeout(() => {
      api.get(`/communities/${community.id}/invite-candidates/`, { params: { q: search } })
        .then(({ data }) => {
          if (active) {
            setCandidates(data);
            setError("");
          }
        })
        .catch((requestError) => {
          if (active) setError(apiError(requestError, "People could not be searched."));
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 220);

    return () => {
      active = false;
      window.clearTimeout(timeout);
    };
  }, [community.id, query]);

  async function invite(candidate) {
    setError("");
    setMessage("");
    try {
      const { data } = await api.post(`/communities/${community.id}/invitations/`, {
        invitee_id: candidate.id,
      });
      setCandidates((current) => current.map((item) => (
        item.id === candidate.id
          ? { ...item, status: "pending", invitation_id: data.id }
          : item
      )));
      setMessage(`Invitation sent to @${candidate.username}.`);
    } catch (requestError) {
      setError(apiError(requestError, "The invitation could not be sent."));
    }
  }

  async function cancelInvitation(candidate) {
    setError("");
    setMessage("");
    try {
      await api.delete(`/communities/invitations/${candidate.invitation_id}/`);
      setCandidates((current) => current.map((item) => (
        item.id === candidate.id
          ? { ...item, status: "available", invitation_id: null }
          : item
      )));
      setMessage(`Invitation to @${candidate.username} cancelled.`);
    } catch (requestError) {
      setError(apiError(requestError, "The invitation could not be cancelled."));
    }
  }

  return (
    <CommunityDialog title={`Invite members to ${community.name}`} onClose={onClose}>
      <label className="block text-sm font-medium" htmlFor="community-user-search">Search by username or display name</label>
      <div className="relative mt-2">
        <Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          id="community-user-search"
          className="input !pl-10"
          value={query}
          onChange={(event) => { setQuery(event.target.value); setMessage(""); }}
          placeholder="Try a username or name"
          maxLength={80}
          autoFocus
        />
      </div>
      <p className="mt-2 text-xs leading-5 text-muted">Only people discoverable through their profile privacy settings are shown.</p>
      {error && <p role="alert" className="mt-4 rounded-xl border border-[#F5B69E] bg-[#F5B69E]/20 px-3 py-2 text-sm">{error}</p>}
      {message && <p role="status" className="mt-4 text-sm font-medium text-brand-dark">{message}</p>}
      <div className="mt-4 space-y-2">
        {query.trim().length < 2 && <p className="rounded-2xl bg-lavender/60 p-4 text-sm text-muted">Enter at least two characters to find people.</p>}
        {loading && <p role="status" className="p-4 text-sm text-muted">Searching…</p>}
        {!loading && query.trim().length >= 2 && !candidates.length && !error && (
          <p className="rounded-2xl bg-lavender/60 p-4 text-sm text-muted">No available people found.</p>
        )}
        {candidates.map((candidate) => (
          <article key={candidate.id} className="flex flex-col gap-3 rounded-2xl border border-line bg-white/80 p-3 sm:flex-row sm:items-center">
            <InitialAvatar name={candidate.display_name || candidate.username} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold">{candidate.display_name || candidate.username}</p>
              <p className="truncate text-xs text-muted">@{candidate.username}</p>
              <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted">{candidate.bio || "A PyConnect community member."}</p>
            </div>
            {candidate.status === "member" ? (
              <span className="shrink-0 rounded-full bg-lavender px-3 py-2 text-xs font-semibold">Already a member</span>
            ) : candidate.status === "pending" ? (
              <div className="flex shrink-0 items-center gap-2">
                <span className="rounded-full bg-[#8DB9F0]/25 px-3 py-2 text-xs font-semibold">Pending invitation</span>
                <button className="btn-secondary !px-3 !py-2 text-xs" onClick={() => cancelInvitation(candidate)}>Cancel</button>
              </div>
            ) : (
              <button className="btn-primary shrink-0 !px-3 !py-2 text-xs" onClick={() => invite(candidate)}>
                <UserPlus size={15} /> Invite
              </button>
            )}
          </article>
        ))}
      </div>
    </CommunityDialog>
  );
}

export function CommunityMembersModal({ community, onClose, onChanged }) {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ results: [], count: 0, next: null, previous: null });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    api.get(`/communities/${community.id}/members/`, { params: { q: query.trim(), page } })
      .then(({ data: result }) => {
        if (active) {
          setData(result);
          setError("");
        }
      })
      .catch((requestError) => {
        if (active) setError(apiError(requestError, "Members could not be loaded."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [community.id, page, query]);

  async function changeRole(member) {
    const role = member.role === "moderator" ? "member" : "moderator";
    setError("");
    try {
      await api.patch(`/communities/${community.id}/members/${member.user_id}/`, { role });
      setData((current) => ({
        ...current,
        results: current.results.map((item) => item.user_id === member.user_id ? { ...item, role } : item),
      }));
      onChanged?.();
    } catch (requestError) {
      setError(apiError(requestError, "The member role could not be changed."));
    }
  }

  async function removeMember(member) {
    setError("");
    try {
      await api.delete(`/communities/${community.id}/members/${member.user_id}/`);
      setData((current) => ({
        ...current,
        count: Math.max(0, current.count - 1),
        results: current.results.filter((item) => item.user_id !== member.user_id),
      }));
      onChanged?.();
    } catch (requestError) {
      setError(apiError(requestError, "The member could not be removed."));
    }
  }

  async function transferOwnership(member) {
    if (!window.confirm(`Transfer ownership of "${community.name}" to @${member.username}? You will become a regular member.`)) return;
    setError("");
    try {
      const { data } = await api.post(`/communities/${community.id}/transfer-ownership/`, { user_id: member.user_id });
      onChanged?.(data);
      onClose();
    } catch (requestError) {
      setError(apiError(requestError, "Ownership could not be transferred."));
    }
  }

  return (
    <CommunityDialog title={`${community.name} members`} onClose={onClose} wide>
      <label className="block text-sm font-medium" htmlFor="community-member-search">Search members</label>
      <div className="relative mt-2">
        <Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          id="community-member-search"
          className="input !pl-10"
          value={query}
          onChange={(event) => { setQuery(event.target.value); setPage(1); }}
          placeholder="Username or display name"
          maxLength={80}
        />
      </div>
      {error && <p role="alert" className="mt-4 rounded-xl border border-[#F5B69E] bg-[#F5B69E]/20 px-3 py-2 text-sm">{error}</p>}
      {loading ? <p role="status" className="py-8 text-center text-sm text-muted">Loading members…</p> : (
        <div className="mt-4 space-y-2">
          {data.results.map((member) => (
            <article key={member.user_id} className="flex flex-col gap-3 rounded-2xl border border-line bg-white/80 p-3 sm:flex-row sm:items-center">
              <InitialAvatar name={member.display_name || member.username} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold">{member.display_name || member.username}</p>
                <p className="truncate text-xs text-muted">@{member.username}</p>
                {member.bio && <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted">{member.bio}</p>}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span className={`rounded-full px-3 py-1.5 text-xs font-semibold ${member.role === "owner" ? "bg-[#F5B69E]/35" : member.role === "moderator" ? "bg-[#8DB9F0]/30" : "bg-lavender"}`}>
                  {member.role === "owner" && <Shield size={12} className="mr-1 inline" />}
                  {member.role}
                </span>
                <span className="text-xs text-muted">Joined {new Date(member.joined_at).toLocaleDateString()}</span>
                {community.is_owner && member.role !== "owner" && (
                  <>
                    <button className="btn-secondary !px-3 !py-2 text-xs" onClick={() => changeRole(member)}>
                      {member.role === "moderator" ? "Demote" : "Promote"}
                    </button>
                    <button className="icon-btn !h-9 !w-9 text-ink" onClick={() => removeMember(member)} aria-label={`Remove @${member.username}`}>
                      <UserMinus size={16} />
                    </button>
                    <button className="btn-secondary !px-3 !py-2 text-xs" onClick={() => transferOwnership(member)}>Transfer owner</button>
                  </>
                )}
                {community.is_moderator && member.role === "member" && (
                  <button className="icon-btn !h-9 !w-9 text-ink" onClick={() => removeMember(member)} aria-label={`Remove @${member.username}`}>
                    <UserMinus size={16} />
                  </button>
                )}
              </div>
            </article>
          ))}
          {!data.results.length && <p className="rounded-2xl bg-lavender/60 p-5 text-center text-sm text-muted">No members match that search.</p>}
          <div className="flex items-center justify-between border-t border-line pt-4">
            <p className="text-xs text-muted">{data.count} member{data.count === 1 ? "" : "s"}</p>
            <div className="flex gap-2">
              <button className="btn-secondary !px-3 !py-2" disabled={!data.previous || page <= 1} onClick={() => setPage((value) => value - 1)} aria-label="Previous members">
                <ChevronLeft size={16} />
              </button>
              <button className="btn-secondary !px-3 !py-2" disabled={!data.next} onClick={() => setPage((value) => value + 1)} aria-label="Next members">
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        </div>
      )}
    </CommunityDialog>
  );
}

export function ShareCommunityModal({ community, onClose }) {
  const [share, setShare] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function createLink() {
    setLoading(true);
    setError("");
    setMessage("");
    try {
      const { data } = await api.post(`/communities/${community.id}/share-link/`);
      setShare(data);
    } catch (requestError) {
      setError(apiError(requestError, "A community link could not be created."));
    } finally {
      setLoading(false);
    }
  }

  async function copyLink() {
    if (!share?.url) return;
    try {
      await navigator.clipboard.writeText(share.url);
      setMessage("Community link copied.");
    } catch {
      setError("Copy is unavailable in this browser. Select and copy the link instead.");
    }
  }

  async function nativeShare() {
    if (!navigator.share || !share?.url) return;
    try {
      await navigator.share({ title: community.name, text: `Join ${community.name} on PyConnect`, url: share.url });
    } catch (shareError) {
      if (shareError.name !== "AbortError") setError("The community link could not be shared.");
    }
  }

  async function revoke() {
    setLoading(true);
    setError("");
    try {
      await api.delete(`/communities/${community.id}/share-link/`);
      setShare(null);
      setMessage("Private invitation link revoked.");
    } catch (requestError) {
      setError(apiError(requestError, "The invitation link could not be revoked."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <CommunityDialog title="Share community" onClose={onClose}>
      <p className="text-sm leading-6 text-muted">
        {community.visibility === "private"
          ? "This one-time invitation link lets one registered member join. It expires in seven days."
          : "Anyone with this public community page can view it and choose to join."}
      </p>
      {error && <p role="alert" className="mt-4 rounded-xl border border-[#F5B69E] bg-[#F5B69E]/20 px-3 py-2 text-sm">{error}</p>}
      {message && <p role="status" className="mt-4 text-sm font-medium text-brand-dark">{message}</p>}
      {share ? (
        <>
          <div className="mt-4 flex gap-2">
            <input className="input min-w-0 !py-2.5 text-xs" readOnly value={share.url} aria-label="Community invitation link" onFocus={(event) => event.target.select()} />
            <button className="btn-primary shrink-0 !px-3" onClick={copyLink} aria-label="Copy community link"><Copy size={16} /></button>
          </div>
          <p className="mt-2 text-xs text-muted">
            {share.expires_at ? `Expires ${new Date(share.expires_at).toLocaleString()}.` : "Public links do not expire."}
            {share.revocable ? " This private link can be used once." : ""}
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            {typeof navigator !== "undefined" && navigator.share && (
              <button className="btn-secondary" onClick={nativeShare}><ExternalLink size={16} /> Share</button>
            )}
            <a className="btn-secondary" target="_blank" rel="noreferrer" href={`https://wa.me/?text=${encodeURIComponent(`Join ${community.name} on PyConnect: ${share.url}`)}`}>
              Share on WhatsApp
            </a>
            {share.revocable && <button className="btn-secondary text-ink" onClick={revoke} disabled={loading}><X size={15} /> Revoke link</button>}
          </div>
        </>
      ) : (
        <button className="btn-primary mt-5 w-full" onClick={createLink} disabled={loading}>
          <Link2 size={16} /> {loading ? "Creating link…" : community.visibility === "private" ? "Create private invitation link" : "Create public community link"}
        </button>
      )}
      {share?.revocable && (
        <button className="btn-secondary mt-3 w-full" onClick={createLink} disabled={loading}>
          Create a new link and revoke the previous one
        </button>
      )}
    </CommunityDialog>
  );
}

export function CommunitySettingsModal({ community, onClose, onSaved }) {
  const [form, setForm] = useState({
    name: community.name,
    description: community.description || "",
    visibility: community.visibility,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function save(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const { data } = await api.patch(`/communities/${community.id}/settings/`, form);
      onSaved(data);
      onClose();
    } catch (requestError) {
      setError(apiError(requestError, "Community settings could not be saved."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <CommunityDialog title="Community settings" onClose={onClose}>
      <form className="space-y-4" onSubmit={save}>
        <label className="block text-sm font-medium">
          Name
          <input className="input mt-2" maxLength={80} required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} />
        </label>
        <label className="block text-sm font-medium">
          Description
          <textarea className="input mt-2 min-h-24 resize-y" maxLength={500} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} />
        </label>
        <label className="block text-sm font-medium">
          Visibility
          <select className="input mt-2" value={form.visibility} onChange={(event) => setForm({ ...form, visibility: event.target.value })}>
            <option value="public">Public — anyone can discover and join</option>
            <option value="private">Private — invitation required</option>
          </select>
        </label>
        <p className="rounded-xl bg-lavender/60 p-3 text-xs leading-5 text-muted">
          Private communities are only listed to their members. Changing a private community to public revokes its active private share links.
        </p>
        {error && <p role="alert" className="text-sm text-ink">{error}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={loading}>{loading ? "Saving…" : "Save settings"}</button>
        </div>
      </form>
    </CommunityDialog>
  );
}

export function CommunityInvitations({ invitations, onAccept, onDecline }) {
  if (!invitations.length) return null;
  return (
    <section className="rounded-3xl border border-white/70 bg-white/75 p-4 shadow-sm backdrop-blur-md sm:p-5">
      <div className="mb-3 flex items-center gap-2">
        <UserPlus size={17} className="text-brand-dark" />
        <h3 className="font-semibold">Community invitations</h3>
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {invitations.map((invitation) => (
          <article key={invitation.id} className="rounded-2xl border border-line bg-white/80 p-4">
            <p className="text-sm font-semibold">{invitation.community_name}</p>
            <p className="mt-1 text-xs text-muted">@{invitation.inviter_username} invited you · expires {new Date(invitation.expires_at).toLocaleDateString()}</p>
            <div className="mt-3 flex gap-2">
              <button className="btn-primary !px-3 !py-2 text-xs" onClick={() => onAccept(invitation)}>Accept</button>
              <button className="btn-secondary !px-3 !py-2 text-xs" onClick={() => onDecline(invitation)}>Decline</button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
