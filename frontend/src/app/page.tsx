"use client";

import { useEffect, useRef, useState } from "react";
import BehindScenes from "@/components/BehindScenes";
import Dock from "@/components/Dock";
import { Camera, Check, Eye, Pencil, Plus, Search, Swap } from "@/components/Icons";
import Logo, { Mark } from "@/components/Logo";
import Notebook from "@/components/Notebook";
import { api, compressImage, type Example, type ReadResult, type TurnResponse, type TutorEvent } from "@/lib/api";
import { pretty, prettyEdit, prettyText } from "@/lib/math";

type Phase = "home" | "reading" | "confirm" | "tutor";
interface Msg { role: "tutor" | "student"; text: string }
type Intro = { kind: "photo"; url: string } | { kind: "text"; title: string; lines: string[] } | null;

const CHAPTER: Record<string, string> = { quadratics: "Quadratic equations", ap: "Arithmetic progressions", linear: "Linear equations" };

function TutorMsg({ children }: { children: React.ReactNode }) {
  return (
    <div className="msg tutor">
      <span className="avatar" aria-hidden><Mark size={18} /></span>
      <div className="bubble"><span className="who">Bhaiya</span>{children}</div>
    </div>
  );
}

function Typing({ label }: { label: string }) {
  return (
    <div className="msg tutor typing-row" aria-label={label}>
      <span className="avatar" aria-hidden><Mark size={18} /></span>
      <div className="bubble typing"><span /><span /><span /><em>{label}</em></div>
    </div>
  );
}

export default function Home() {
  const [phase, setPhase] = useState<Phase>("home");
  const [examples, setExamples] = useState<Example[]>([]);
  const [question, setQuestion] = useState("");
  const [typed, setTyped] = useState(false);
  const [typedSteps, setTypedSteps] = useState("");
  const [read, setRead] = useState<ReadResult | null>(null);
  const [intro, setIntro] = useState<Intro>(null);
  const [questionEdited, setQuestionEdited] = useState(false);
  const [turn, setTurn] = useState<TurnResponse | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // ?bts=1 opens the "behind the scenes" panel (for demos). Only rendered on the tutor screen,
  // so reading window here can't cause a hydration mismatch.
  const [showBts, setShowBts] = useState(() => typeof window !== "undefined" && new URLSearchParams(window.location.search).has("bts"));
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => { api.examples().then(setExamples).catch(() => setExamples([])); }, []);
  // Chat behaviour: keep the newest message in view. The composer is the last thing on the page,
  // so scrolling to the very bottom never hides a message behind it.
  useEffect(() => {
    if (phase === "home") return;
    requestAnimationFrame(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "smooth" }));
  }, [msgs, busy, phase]);

  const restart = () => {
    if (intro?.kind === "photo") URL.revokeObjectURL(intro.url);
    setPhase("home"); setRead(null); setTurn(null); setMsgs([]); setError(""); setQuestion(""); setTypedSteps("");
    setQuestionEdited(false); setIntro(null); setTyped(false);
    window.scrollTo({ top: 0 });
  };

  async function onPhoto(file: File) {
    setError(""); setIntro({ kind: "photo", url: URL.createObjectURL(file) }); setPhase("reading");
    try {
      const img = await compressImage(file);
      const r = await api.readPhoto(img, question);
      setRead(r); setPhase("confirm");
    } catch (e) {
      setError((e as Error).message); setPhase("home");
    }
  }

  async function onTyped() {
    const steps = typedSteps.split("\n").map((s) => s.trim()).filter(Boolean);
    if (!question.trim() || !steps.length) { setError("Write the question and at least one line of your working."); return; }
    setError(""); setIntro({ kind: "text", title: question.trim(), lines: steps }); setPhase("reading");
    try {
      setRead(await api.readText(question, steps)); setPhase("confirm");
    } catch (e) {
      setError((e as Error).message); setPhase("home");
    }
  }

  function pickSample(ex: Example) {
    setIntro({ kind: "text", title: ex.question, lines: ex.steps });
    setRead(ex); setQuestionEdited(false); setPhase("confirm");
  }

  async function begin(r: ReadResult) {
    setError(""); setBusy(true);
    try {
      let ready = r;
      if (questionEdited) ready = { ...(await api.readText(r.question, r.steps)), steps: r.steps, question: r.question };
      const t = await api.start(ready);
      setRead(ready); setTurn(t); setMsgs(t.messages.map((m) => ({ role: "tutor", text: m.text }))); setPhase("tutor");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function send(ev: TutorEvent, echo?: string) {
    if (!turn || busy) return;
    if (echo) setMsgs((m) => [...m, { role: "student", text: echo }]);
    setBusy(true); setError("");
    try {
      const t = await api.send(turn.session_id, ev);
      setTurn(t); setMsgs((m) => [...m, ...t.messages.map((x) => ({ role: "tutor" as const, text: x.text }))]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const inSession = phase !== "home";
  const hasSide = phase === "tutor" && !!turn && !!read;
  // The student's marked-up copy: a side panel on desktop, pinned inside the chat on phones.
  const copyEl = hasSide ? (
    <Notebook question={read!.question} steps={read!.steps} chapter={read!.chapter}
      states={turn!.ui.step_states} highlight={turn!.ui.highlight} region={turn!.ui.region ?? null}
      tappable={turn!.ui.mode === "locate" && !busy}
      onTap={(i) => send({ type: "tap_step", index: i }, `Step ${i + 1}?`)} />
  ) : null;

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <button className="brand" onClick={restart} aria-label="Seekho AI home">
            <Logo />
          </button>
          <nav className="top-actions">
            {phase === "tutor" && (
              <button className={`chip-btn${showBts ? " on" : ""}`} onClick={() => setShowBts((v) => !v)} aria-pressed={showBts}>
                <Eye /> <span className="hide-sm">Behind the scenes</span>
              </button>
            )}
            {inSession && (
              <button className="chip-btn solid" onClick={restart}><Plus /> <span className="hide-sm">New question</span></button>
            )}
          </nav>
        </div>
      </header>

      {/* ------------------------------------------------------------ empty state */}
      {phase === "home" && (
        <main className="home">
          <div className="welcome">
            <div className="orb" aria-hidden><Mark size={40} /></div>
            <p className="kicker">Class 10 maths · Hinglish tutor</p>
            <h1>Answer nahi milega.<br /><span className="grad-text">Galti zaroor milegi.</span></h1>
            <p className="lede">
              Send a photo of your working. I check every line, then help you find where your thinking slipped, so you fix it yourself.
            </p>
          </div>

          <div className="composer home-composer">
            {error && <div className="error" role="alert">{error}</div>}
            {!typed ? (
              <>
                <input className="bare-input" value={question} onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Type the question (optional)" aria-label="Question (optional)" />
                <div className="composer-actions">
                  <button className="btn" onClick={() => fileRef.current?.click()}><Camera size={20} /> Upload photo of your copy</button>
                  <button className="btn ghost" onClick={() => setTyped(true)}><Pencil size={18} /> Type it instead</button>
                  <input ref={fileRef} type="file" accept="image/*" capture="environment" hidden
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) onPhoto(f); e.target.value = ""; }} />
                </div>
              </>
            ) : (
              <>
                <div className="field">
                  <label htmlFor="tq">Question</label>
                  <input id="tq" className="input" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Solve: (x + 3)^2 = 49" />
                </div>
                <div className="field">
                  <label htmlFor="ts">Your working, one step per line</label>
                  <textarea id="ts" className="textarea handin" rows={4} value={typedSteps} onChange={(e) => setTypedSteps(e.target.value)}
                    placeholder={"(x + 3)^2 = 49\nx^2 + 9 = 49\nx^2 = 40"} />
                </div>
                <div className="composer-actions">
                  <button className="btn" onClick={onTyped}><Check size={18} /> Check my working</button>
                  <button className="btn ghost" onClick={() => setTyped(false)}><Camera size={18} /> Use a photo instead</button>
                </div>
              </>
            )}
          </div>

          {examples.length > 0 && (
            <section className="suggest" aria-labelledby="try">
              <p className="eyebrow" id="try">No copy handy? Try a student&apos;s</p>
              <div className="samples">
                {examples.map((ex) => (
                  <button key={ex.id} className="sample" onClick={() => pickSample(ex)}>
                    <span className="sample-tag">{CHAPTER[ex.chapter || ""] || "Algebra"}</span>
                    <span className="hand">{pretty(ex.question)}</span>
                    <small>{pretty(ex.label.split(" — ").pop() || ex.label)}</small>
                  </button>
                ))}
              </div>
            </section>
          )}

          <ul className="pillars">
            <li><span className="pi"><Check /></span><b>Every line checked</b><small>by a maths engine, not a guess</small></li>
            <li><span className="pi"><Search /></span><b>You find the slip</b><small>hints only when you need them</small></li>
            <li><span className="pi"><Swap /></span><b>Then teach it back</b><small>so it sticks for the exam</small></li>
          </ul>

          <footer className="disclaimer">Prototype built for Seekho&apos;s AI Intern assignment. Not an official Seekho product.</footer>
        </main>
      )}

      {/* ------------------------------------------------------------ conversation */}
      {inSession && (
        <main className={`session${hasSide ? " with-side" : ""}`}>
          {hasSide && (
            <aside className="copy-panel desk-only">
              {copyEl}
              {showBts && <BehindScenes state={turn!.state} />}
            </aside>
          )}

          <div className="chat">
            <div className="thread" aria-live="polite">
              {intro && (
                <div className={`msg student${intro.kind === "text" && hasSide ? " desk-only" : ""}`}>
                  <div className="bubble attach">
                    {intro.kind === "photo"
                      // eslint-disable-next-line @next/next/no-img-element
                      ? <img src={intro.url} alt="Photo of my working" />
                      : <span className="mini-copy"><b className="hand">{pretty(intro.title)}</b>{intro.lines.map((l, i) => <span key={i} className="hand">{pretty(l)}</span>)}</span>}
                    <span className="attach-cap">Where did I go wrong?</span>
                  </div>
                </div>
              )}

              {hasSide && <div className="mob-only inline-copy">{copyEl}{showBts && <BehindScenes state={turn!.state} />}</div>}

              {phase === "reading" && <Typing label="Reading your copy" />}

              {phase === "confirm" && read && (
                <TutorMsg>
                  <p className="p">Maine yeh padha. Koi line galat padhi ho toh theek kar do. Apni galtiyan waise hi rehne do, wahi toh dhoondhni hain.</p>
                  {read.formalisation_consistent === false && (
                    <div className="notice">I&apos;m not fully sure I understood the question. Please check it before we start.</div>
                  )}
                  <div className="confirm-card">
                    <label className="mini-label" htmlFor="cq">Question</label>
                    <input id="cq" className="edit-q handin" value={prettyEdit(read.question)}
                      onChange={(e) => { setRead({ ...read, question: e.target.value }); setQuestionEdited(true); }} />
                    <label className="mini-label">Your working</label>
                    {read.steps.map((s, i) => (
                      <div key={i} className="edit-line">
                        <span className="ln">{i + 1}</span>
                        <input value={prettyEdit(s)} aria-label={`Step ${i + 1}`}
                          onChange={(e) => setRead({ ...read, steps: read.steps.map((x, j) => (j === i ? e.target.value : x)) })} />
                        <button className="icon-btn" aria-label={`Delete step ${i + 1}`}
                          onClick={() => setRead({ ...read, steps: read.steps.filter((_, j) => j !== i) })}>×</button>
                      </div>
                    ))}
                    <button className="text-btn" onClick={() => setRead({ ...read, steps: [...read.steps, ""] })}><Plus size={16} /> Add a line</button>
                  </div>
                  <div className="btn-row">
                    <button className="btn" disabled={busy} onClick={() => begin(read)}>{busy ? "Checking every line…" : "Yes, that's my working"}</button>
                    <button className="btn ghost" onClick={restart}>Start over</button>
                  </div>
                </TutorMsg>
              )}

              {phase === "tutor" && msgs.map((m, i) => m.role === "tutor"
                ? <TutorMsg key={i}><span className="p">{prettyText(m.text)}</span></TutorMsg>
                : <div key={i} className="msg student"><div className="bubble">{prettyText(m.text)}</div></div>)}

              {phase === "tutor" && busy && <Typing label="Bhaiya is thinking" />}
              {error && <div className="error" role="alert">{error}</div>}
            </div>

            {phase === "tutor" && turn && read && (
              <Dock ui={turn.ui} steps={read.steps} busy={busy} onEvent={send} onRestart={restart} />
            )}

          </div>
        </main>
      )}
    </div>
  );
}
