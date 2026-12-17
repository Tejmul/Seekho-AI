"use client";

import { Arrow, Camera, Check, Close } from "./Icons";
import Logo, { Mark } from "./Logo";
import Notebook from "./Notebook";

interface Props { onStart: () => void; onExample: () => void }

// A static, real-component preview of the tutor (different question from the samples).
const PREVIEW = {
  question: "Solve: 2(x + 4) = 18",
  steps: ["2(x + 4) = 18", "2x + 4 = 18", "2x = 14", "x = 7"],
  states: ["ok", "wrong", "carried", "carried"] as const,
};

function Preview() {
  return (
    <div className="window" aria-hidden>
      <div className="window-bar"><i /><i /><i /><span>seekho ai</span></div>
      <div className="window-body">
        <div className="window-chat">
          <div className="msg tutor">
            <span className="avatar"><Mark size={16} /></span>
            <div className="bubble"><span className="who">Bhaiya</span><span className="p">Step 1 bilkul sahi hai. Ab step 2 dekho: 2(x + 4) kholte waqt 2 kis kis se multiply hota hai?</span></div>
          </div>
          <div className="msg student"><div className="bubble">Arre, 4 se bhi! 2x + 8 hona chahiye.</div></div>
          <div className="msg tutor">
            <span className="avatar"><Mark size={16} /></span>
            <div className="bubble"><span className="who">Bhaiya</span><span className="p">Bilkul! Ab step 2 theek karke aage solve karo. Answer tum khud nikaloge.</span></div>
          </div>
          <div className="fake-input">Rewrite step 2…<b><Arrow size={16} /></b></div>
        </div>
        <div className="window-side">
          <Notebook question={PREVIEW.question} steps={PREVIEW.steps} chapter="linear" states={[...PREVIEW.states]} highlight={1} />
        </div>
      </div>
    </div>
  );
}

export default function Landing({ onStart, onExample }: Props) {
  return (
    <main className="landing">
      <section className="hero">
        <span className="hero-pill"><i /> Class 10 maths tutor · English, Hinglish, हिंदी</span>
        <h1>Find where your maths went wrong.<br /><span className="dim">Then fix it yourself.</span></h1>
        <p className="hero-sub">
          Send a photo of your maths working. Seekho AI checks every line and coaches you to find and fix the mistake yourself, instead of handing you the answer.
        </p>
        <div className="hero-cta">
          <button className="btn lg" onClick={onStart}><Camera size={18} /> Upload your copy</button>
          <button className="btn ghost lg" onClick={onExample}>Try an example</button>
        </div>
        <ul className="hero-proof">
          <li><b>22 / 22</b><span>mistakes located in tests</span></li>
          <li><b>0</b><span>answers given away</span></li>
          <li><b>3</b><span>algebra chapters</span></li>
        </ul>
      </section>

      <section className="preview"><Preview /></section>

      <section className="section" id="how">
        <div className="section-head">
          <p className="eyebrow">How it works</p>
          <h2>From &ldquo;pata nahi&rdquo; to &ldquo;samajh gaya&rdquo; in three steps</h2>
        </div>
        <ol className="steps">
          <li className="step">
            <span className="step-n">Step 1</span>
            <h3>Send your copy</h3>
            <p>A photo of your notebook, or type it in. You confirm every line was read correctly, mistakes included.</p>
          </li>
          <li className="step">
            <span className="step-n">Step 2</span>
            <h3>Find the slip yourself</h3>
            <p>Tap the line you think went wrong. Stuck? Hints get stronger only when you need them: numbers to try, then an easier twin question.</p>
          </li>
          <li className="step">
            <span className="step-n">Step 3</span>
            <h3>Teach it back</h3>
            <p>Roles flip. Bhaiya makes your old mistake on a new example, and you correct him. That&apos;s how it sticks for the exam.</p>
          </li>
        </ol>
      </section>

      <section className="section" id="why">
        <div className="section-head">
          <p className="eyebrow">Why it&apos;s different</p>
          <h2>Most AI apps solve it for you. This one makes you better at solving.</h2>
        </div>
        <div className="compare">
          <div className="compare-card theirs">
            <h3>Typical homework AI</h3>
            <ul>
              <li><Close size={16} /><span>Shows the full solution in one go</span></li>
              <li><Close size={16} /><span>You copy it, and the same mistake comes back in the exam</span></li>
              <li><Close size={16} /><span>Can confidently mark correct maths as wrong</span></li>
            </ul>
          </div>
          <div className="compare-card ours">
            <h3>Seekho AI</h3>
            <ul>
              <li><Check size={16} /><span>Checks every line with a maths engine, so verdicts are exact</span></li>
              <li><Check size={16} /><span>Points you to your own broken line and never hands over the answer</span></li>
              <li><Check size={16} /><span>Adapts to you: quick learners finish in about 4 messages, stuck students get step-by-step help</span></li>
            </ul>
          </div>
        </div>
      </section>

      <section className="section cta-band">
        <h2>Ready to find your galti?</h2>
        <p className="section-sub">All it takes is a photo and a couple of minutes.</p>
        <button className="btn lg" onClick={onStart}><Camera size={18} /> Upload your copy</button>
      </section>

      <footer className="site-footer">
        <div className="site-footer-inner">
          <Logo />
          <span>Prototype built for Seekho&apos;s AI Intern assignment. Not an official Seekho product.</span>
        </div>
      </footer>
    </main>
  );
}
