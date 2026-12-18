"use client";

import { useEffect, useRef, useState } from "react";
import BehindScenes from "@/components/BehindScenes";
import Dock from "@/components/Dock";
import { Camera, Chart, Check, Eye, Pencil, Plus } from "@/components/Icons";
import Landing from "@/components/Landing";
import Logo, { Mark } from "@/components/Logo";
import Notebook from "@/components/Notebook";
import LangPicker from "@/components/LangPicker";
import ThemeToggle from "@/components/ThemeToggle";
import Progress from "@/components/Progress";
import Visual from "@/components/Visual";
import Thinking from "@/components/Thinking";
import TrackBar from "@/components/TrackBar";
import { api, compressImage, type Example, type ReadResult, type TurnResponse, type TutorEvent, type Visual as V } from "@/lib/api";
import { saveSession } from "@/lib/progress";
import { saveReport } from "@/lib/reports";
import { strings, useLangChoice, type Lang } from "@/lib/lang";
import { pretty, prettyEdit, prettyText } from "@/lib/math";

type Phase = "landing" | "home" | "reading" | "confirm" | "tutor";
interface Msg { role: "tutor" | "student"; text: string; visual?: V }
type Intro = { kind: "photo"; url: string } | { kind: "text"; title: string; lines: string[] } | null;

function TutorMsg({ children }: { children: React.ReactNode }) {
  return (
    <div className="msg tutor">
      <span className="avatar" aria-hidden><Mark size={16} /></span>
      <div className="bubble"><span className="who">Bhaiya</span>{children}</div>
    </div>
  );
}

function Typing({ label }: { label: string }) {
  return (
    <div className="msg tutor typing-row" aria-label={label}>
      <span className="avatar" aria-hidden><Mark size={16} /></span>
      <div className="bubble typing"><span /><span /><span /><em>{label}</em></div>
    </div>
  );
}

export default function Home() {
  const [phase, setPhase] = useState<Phase>("landing");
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
  const [sheet, setSheet] = useState<"progress" | null>(null);
  // The student's name, remembered on this device: Bhaiya and the report address them by it.
  const [name, setName] = useState(() => { try { return localStorage.getItem("seekho-name") || ""; } catch { return ""; } });
  const saveName = (n: string) => { setName(n); try { localStorage.setItem("seekho-name", n); } catch {} };
  const [langChoice, setLangChoice] = useLangChoice();
  // An explicit choice applies instantly; "auto" follows what the backend detected from the student.
  const lang: Lang = langChoice !== "auto" ? langChoice : turn?.lang ?? "en";
  const t = strings(lang);

  useEffect(() => { api.examples().then(setExamples).catch(() => setExamples([])); }, []);
  // Chat behaviour: keep the newest message in view. The composer is the last thing on the page,
  // so scrolling to the very bottom never hides a message behind it.
  useEffect(() => {
    if (phase === "home" || phase === "landing") return;
    requestAnimationFrame(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "smooth" }));
  }, [msgs, busy, phase]);

  const restart = (to: Phase = "home") => {
    if (intro?.kind === "photo") URL.revokeObjectURL(intro.url);
    setPhase(to); setRead(null); setTurn(null); setMsgs([]); setError(""); setQuestion(""); setTypedSteps("");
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
    // Typed working needs no "here's what I read" screen: the student just wrote it. One click, one request.
    setError(""); setIntro({ kind: "text", title: question.trim(), lines: steps }); setPhase("reading");
    try {
      const ready = await api.readText(question, steps);
      const first = await api.start(ready, langChoice, name.trim());
      setRead(ready); setTurn(first); setMsgs(first.messages.map((m) => ({ role: "tutor", text: m.text, visual: m.visual }))); setPhase("tutor");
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
      const first = await api.start(ready, langChoice, name.trim());
      setRead(ready); setTurn(first); setMsgs(first.messages.map((m) => ({ role: "tutor", text: m.text, visual: m.visual }))); setPhase("tutor");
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
      const r = await api.send(turn.session_id, { lang: langChoice, ...ev });
      setTurn(r);
      const incoming = r.messages.map((x) => ({ role: "tutor" as const, text: x.text, visual: x.visual }));
      if (r.ui.mode === "done" && r.ui.summary && read) {
        saveSession(r.session_id, read.question, r.ui.summary, name.trim());
        saveReport({ id: r.session_id, at: Date.now(), name: name.trim(), question: read.question, steps: read.steps, summary: r.ui.summary });
      }
      setMsgs((m) => {
        if (!r.replace_last) return [...m, ...incoming];
        const at = m.map((x) => x.role).lastIndexOf("tutor");
        return at < 0 ? [...m, ...incoming] : [...m.slice(0, at), { ...incoming[0], visual: m[at].visual }, ...m.slice(at + 1)];
      });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  // Switching language mid-session: Bhaiya says his current message again in the new language.
  function changeLang(l: typeof langChoice) {
    setLangChoice(l);
    if (phase === "tutor" && turn && !busy) send({ type: "set_lang", lang: l });
  }

  const inSession = phase !== "home" && phase !== "landing";
  const hasSide = phase === "tutor" && !!turn && !!read;
  // The student's marked-up copy: a side panel on desktop, pinned inside the chat on phones.
  const copyEl = hasSide ? (
    <Notebook question={read!.question} steps={read!.steps} chapter={read!.chapter}
      states={turn!.ui.step_states} highlight={turn!.ui.highlight} region={turn!.ui.region ?? null}
      tappable={turn!.ui.mode === "locate" && !busy}
      onTap={(i) => send({ type: "tap_step", index: i }, t.stepEcho(i + 1))} />
  ) : null;

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <button className="brand" onClick={() => restart("landing")} aria-label="Seekho AI home">
            <Logo />
          </button>
          <nav className="top-actions">
            <LangPicker value={langChoice} onChange={changeLang} speaking={phase === "tutor" ? turn?.lang : undefined} />
            <ThemeToggle />
            {phase !== "landing" && (
              <button className="chip-btn" onClick={() => setSheet("progress")} aria-label="My learning profile">
                <Chart /> <span className="hide-sm">My progress</span>
              </button>
            )}
            {phase === "landing" && (
              <>
                <a className="nav-link" href="#how">How it works</a>
                <a className="nav-link" href="#why">Why it&apos;s different</a>
                <button className="chip-btn solid" onClick={() => restart("home")}>Try it now</button>
              </>
            )}
            {phase === "tutor" && (
              <button className={`chip-btn${showBts ? " on" : ""}`} onClick={() => setShowBts((v) => !v)} aria-pressed={showBts}>
                <Eye /> <span className="hide-sm">Behind the scenes</span>
              </button>
            )}
            {inSession && (
              <button className="chip-btn solid" onClick={() => restart("home")}><Plus /> <span className="hide-sm">New question</span></button>
            )}
          </nav>
        </div>
      </header>

      {phase === "landing" && (
        <Landing onStart={() => restart("home")}
          onExample={() => { const ex = examples.find((e) => e.id === "demo-concept") ?? examples[0]; if (ex) pickSample(ex); else restart("home"); }} />
      )}

      {/* ------------------------------------------------------------ start screen */}
      {phase === "home" && (
        <main className="home">
          <div className="welcome">
            <h1>Send your maths working</h1>
            <p className="lede">A photo of your copy works best. Every line gets checked, and you find the mistake yourself.</p>
          </div>

          <div className="composer home-composer">
            {error && <div className="error" role="alert">{error}</div>}
            <div className="name-row">
              <label htmlFor="sn">Your name</label>
              <input id="sn" className="bare-input" value={name} onChange={(e) => saveName(e.target.value)} placeholder="e.g. Tejmul" autoComplete="given-name" maxLength={30} />
            </div>
            {!typed ? (
              <>
                <input className="bare-input" value={question} onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Type the question (optional)" aria-label="Question (optional)" />
                <div className="composer-actions">
                  <button className="btn" onClick={() => fileRef.current?.click()}><Camera size={18} /> Upload photo</button>
                  <button className="btn ghost" onClick={() => setTyped(true)}><Pencil size={16} /> Type working instead</button>
                  <input ref={fileRef} type="file" accept="image/*" capture="environment" hidden
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) onPhoto(f); e.target.value = ""; }} />
                </div>
              </>
            ) : (
              <>
                <div className="field">
                  <label htmlFor="tq">Question</label>
                  <input id="tq" className="input" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Solve: x^2 + 4x - 5 = 0" />
                </div>
                <div className="field">
                  <label htmlFor="ts">Your working, one step per line</label>
                  <textarea id="ts" className="textarea handin" rows={4} value={typedSteps} onChange={(e) => setTypedSteps(e.target.value)}
                    placeholder={"x^2 + 4x - 5 = 0\nx(x + 4) = 5\nx = 5 or x + 4 = 5"} />
                </div>
                <div className="composer-actions">
                  <button className="btn" onClick={onTyped}><Check size={18} /> Check my working</button>
                  <button className="btn ghost" onClick={() => setTyped(false)}><Camera size={18} /> Use a photo instead</button>
                </div>
              </>
            )}
          </div>

          {examples.length > 0 && (
            <div className="examples">
              <span className="examples-label">Try an example</span>
              <div className="samples">
                {examples.map((ex) => (
                  <button key={ex.id} className="sample" onClick={() => pickSample(ex)}>
                    {pretty(ex.question.replace(/^Solve:\s*/i, ""))}
                    {ex.tag && <span className="sample-tag">{ex.tag}</span>}
                  </button>
                ))}
              </div>
            </div>
          )}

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
                    <span className="attach-cap">{t.ask}</span>
                  </div>
                </div>
              )}

              {hasSide && <div className="mob-only inline-copy">{copyEl}{showBts && <BehindScenes state={turn!.state} />}</div>}

              {phase === "reading" && (
                <Thinking stages={intro?.kind === "photo"
                  ? ["Looking at your photo", "Copying every line exactly, mistakes included", "Understanding the question", "Almost ready"]
                  : ["Solving the question myself", "Checking each of your lines", "Finding where your thinking broke", "Getting Bhaiya ready"]} />
              )}

              {phase === "confirm" && read && (
                <TutorMsg>
                  <p className="p">{t.confirm}</p>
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
                    <button className="btn ghost" onClick={() => restart("home")}>Start over</button>
                  </div>
                </TutorMsg>
              )}

              {phase === "tutor" && msgs.map((m, i) => m.role === "tutor"
                ? <TutorMsg key={i}><span className="p">{prettyText(m.text)}</span>{m.visual && <Visual v={m.visual} />}</TutorMsg>
                : <div key={i} className="msg student"><div className="bubble">{prettyText(m.text)}</div></div>)}

              {phase === "confirm" && busy && (
                <Thinking stages={["Solving it myself, so I know the right answer", "Checking each of your lines",
                  "Finding where your thinking broke", "Getting Bhaiya ready"]} />
              )}
              {phase === "tutor" && busy && <Thinking every={1800} stages={["Checking your answer", "Bhaiya is writing"]} />}
              {error && <div className="error" role="alert">{error}</div>}
            </div>

            {phase === "tutor" && turn && read && turn.state.track && (
              <TrackBar track={turn.state.track} mode={turn.ui.mode} />
            )}
            {phase === "tutor" && turn && read && (
              <Dock ui={turn.ui} steps={read.steps} busy={busy} t={t} onEvent={send} onRestart={() => restart("home")}
                onReport={() => window.open(`/report/${turn.session_id}`, "_blank")} />
            )}

          </div>
        </main>
      )}

      {sheet === "progress" && <Progress name={name.trim()} onClose={() => setSheet(null)} />}
    </div>
  );
}
