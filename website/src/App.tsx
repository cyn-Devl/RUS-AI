import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { Session } from "@supabase/supabase-js";
import { supabase } from "./lib/supabase";

type Conversation = {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
};

type ChatMessage = {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
};

const RUS_ICON =
  "https://cdn.phototourl.com/anon/2026-12-06-673a4170-1b5e-47c3-bc13-a7163cd95300.png";

export default function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversation, setActiveConversation] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!supabase) {
      setAuthLoading(false);
      return;
    }

    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setAuthLoading(false);
    });

    const { data } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession);
      setActiveConversation(null);
      setMessages([]);
    });

    return () => data.subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (!supabase || !session?.user) {
      setConversations([]);
      return;
    }

    let cancelled = false;
    async function loadConversations() {
      const { data, error } = await supabase!
        .from("conversations")
        .select("id,title,created_at,updated_at")
        .order("updated_at", { ascending: false });

      if (cancelled) return;
      if (error) {
        setNotice("Couldn't load your saved chats. Check the RUS database setup.");
        return;
      }
      setConversations(data ?? []);
    }

    void loadConversations();
    return () => {
      cancelled = true;
    };
  }, [session]);

  useEffect(() => {
    if (!supabase || !activeConversation) {
      setMessages([]);
      return;
    }

    let cancelled = false;
    async function loadMessages() {
      const { data, error } = await supabase!
        .from("messages")
        .select("id,conversation_id,role,content,created_at")
        .eq("conversation_id", activeConversation)
        .order("created_at", { ascending: true });

      if (cancelled) return;
      if (error) {
        setNotice("Couldn't open that conversation.");
        return;
      }
      setMessages((data ?? []) as ChatMessage[]);
    }

    void loadMessages();
    return () => {
      cancelled = true;
    };
  }, [activeConversation]);

  async function signInWithGoogle() {
    if (!supabase) return;
    setNotice("");
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: window.location.origin },
    });
    if (error) setNotice(error.message);
  }

  async function signOut() {
    if (!supabase) return;
    await supabase.auth.signOut();
  }

  async function createConversation() {
    if (!supabase || !session?.user) return;
    setBusy(true);
    setNotice("");
    const { data, error } = await supabase
      .from("conversations")
      .insert({ user_id: session.user.id, title: "New chat" })
      .select("id,title,created_at,updated_at")
      .single();

    if (error) {
      setNotice("Couldn't create a chat. Check that the RUS database schema is installed.");
      setBusy(false);
      return;
    }

    setConversations((current) => [data, ...current]);
    setActiveConversation(data.id);
    setMessages([]);
    setBusy(false);
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = draft.trim();
    if (!content || !supabase || !session?.user || busy) return;

    setBusy(true);
    setNotice("");
    let conversationId = activeConversation;

    if (!conversationId) {
      const { data, error } = await supabase
        .from("conversations")
        .insert({
          user_id: session.user.id,
          title: content.slice(0, 48) || "New chat",
        })
        .select("id,title,created_at,updated_at")
        .single();

      if (error || !data) {
        setNotice("Couldn't save this chat. Please try again.");
        setBusy(false);
        return;
      }
      conversationId = data.id;
      setActiveConversation(data.id);
      setConversations((current) => [data, ...current]);
    }

    const { data: saved, error: messageError } = await supabase
      .from("messages")
      .insert({
        conversation_id: conversationId,
        role: "user",
        content,
      })
      .select("id,conversation_id,role,content,created_at")
      .single();

    if (messageError || !saved) {
      setNotice("Your message couldn't be saved. Please try again.");
      setBusy(false);
      return;
    }

    setMessages((current) => [...current, saved as ChatMessage]);
    setDraft("");

    const title = content.slice(0, 48) || "New chat";
    await supabase
      .from("conversations")
      .update({ title, updated_at: new Date().toISOString() })
      .eq("id", conversationId);

    setConversations((current) =>
      current.map((chat) =>
        chat.id === conversationId
          ? { ...chat, title, updated_at: new Date().toISOString() }
          : chat,
      ),
    );

    setNotice("Saved. RUS's own inference server is not connected yet, so it can't generate a reply on the website yet.");
    setBusy(false);
  }

  async function deleteConversation(id: string) {
    if (!supabase) return;
    const { error } = await supabase.from("conversations").delete().eq("id", id);
    if (error) {
      setNotice("Couldn't delete that conversation.");
      return;
    }
    setConversations((current) => current.filter((chat) => chat.id !== id));
    if (activeConversation === id) {
      setActiveConversation(null);
      setMessages([]);
    }
  }

  if (authLoading) {
    return <main className="center-screen"><div className="loader" /><span>Loading RUS…</span></main>;
  }

  if (!supabase) {
    return (
      <main className="center-screen">
        <div className="setup-card">
          <img src={RUS_ICON} alt="RUS crab" className="mascot" />
          <p className="eyebrow">RUS ACCOUNT SYSTEM</p>
          <h1>Almost ready.</h1>
          <p>Add the RUS Supabase URL and publishable key to the website environment to activate sign-in and saved chats.</p>
          <span className="muted">No private service key belongs in the browser.</span>
        </div>
      </main>
    );
  }

  if (!session) {
    return (
      <main className="center-screen">
        <section className="login-card">
          <div className="brand-mark"><img src={RUS_ICON} alt="RUS crab" /></div>
          <p className="eyebrow">YOUR PERSONAL AI WORKSPACE</p>
          <h1>Meet <span>RUS.</span></h1>
          <p className="subcopy">A new kind of independent AI project. Sign in to keep your conversations saved to your account.</p>
          <button className="google-button" onClick={signInWithGoogle}>
            <GoogleMark /> Continue with Google
          </button>
          <p className="fine-print">Your Google password is handled by Google. RUS never asks you to share it.</p>
          {notice && <p className="notice">{notice}</p>}
        </section>
        <span className="bottom-note">RUS · Independent AI project</span>
      </main>
    );
  }

  return (
    <main className="workspace">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <img src={RUS_ICON} alt="" />
          <span>RUS</span>
          <span className="version">WEB</span>
        </div>
        <button className="new-chat" onClick={createConversation} disabled={busy}>＋ <span>New chat</span></button>
        <p className="section-label">YOUR CHATS</p>
        <div className="chat-list">
          {conversations.map((chat) => (
            <div className={`chat-row ${activeConversation === chat.id ? "selected" : ""}`} key={chat.id}>
              <button className="chat-open" onClick={() => setActiveConversation(chat.id)}>{chat.title}</button>
              <button className="chat-delete" aria-label={`Delete ${chat.title}`} onClick={() => deleteConversation(chat.id)}>×</button>
            </div>
          ))}
          {conversations.length === 0 && <p className="empty-list">Your saved chats will appear here.</p>}
        </div>
        <div className="account">
          <div className="avatar">{(session.user.email ?? "R").slice(0, 1).toUpperCase()}</div>
          <div className="account-copy"><strong>{session.user.user_metadata?.full_name ?? "RUS user"}</strong><span>{session.user.email}</span></div>
          <button className="signout" onClick={signOut} title="Sign out">↗</button>
        </div>
      </aside>

      <section className="chat-area">
        <header className="topbar">
          <span>RUS <span className="muted">/</span> {activeConversation ? conversations.find((c) => c.id === activeConversation)?.title ?? "Chat" : "New conversation"}</span>
          <span className="connection"><i /> Account connected</span>
        </header>
        <div className="messages">
          {messages.length === 0 ? (
            <div className="welcome">
              <img src={RUS_ICON} alt="RUS crab" />
              <p className="eyebrow">INDEPENDENT AI PROJECT</p>
              <h1>Where should we start?</h1>
              <p>Your conversations are saved to your Google account.</p>
            </div>
          ) : (
            messages.map((message) => (
              <article className={`message ${message.role}`} key={message.id}>
                <div className="message-label">{message.role === "user" ? "YOU" : "RUS"}</div>
                <p>{message.content}</p>
              </article>
            ))
          )}
        </div>
        <div className="composer-wrap">
          {notice && <p className="notice inline-notice">{notice}</p>}
          <form className="composer" onSubmit={sendMessage}>
            <textarea value={draft} onChange={(event) => setDraft(event.target.value)} placeholder="Message RUS…" rows={1} onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }} />
            <button type="submit" disabled={!draft.trim() || busy} aria-label="Save message">↑</button>
          </form>
          <p className="composer-footnote">Messages are saved privately. RUS replies will be enabled when its model server is connected.</p>
        </div>
      </section>
    </main>
  );
}

function GoogleMark() {
  return <svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5Z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.93c-.58 2.96-2.26 5.48-4.75 7.18l7.73 6C44.42 37.96 46.98 31.85 46.98 24.55Z"/><path fill="#FBBC05" d="M10.53 28.59A14.4 14.4 0 0 1 9.75 24c0-1.59.27-3.13.76-4.59l-7.98-6.19A23.9 23.9 0 0 0 0 24c0 3.87.93 7.53 2.56 10.78l7.97-6.19Z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.91-5.8l-7.73-6c-2.14 1.44-4.89 2.3-8.18 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48Z"/></svg>;
}
