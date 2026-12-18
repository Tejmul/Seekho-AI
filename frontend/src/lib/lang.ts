"use client";

import { useSyncExternalStore } from "react";

/** What the student picked. "auto" mirrors the language they write in. */
export type LangChoice = "auto" | "en" | "hinglish" | "hi";
/** The language Bhaiya is actually speaking right now. */
export type Lang = "en" | "hinglish" | "hi";

export const LANG_OPTIONS: { value: LangChoice; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "en", label: "English" },
  { value: "hinglish", label: "Hinglish" },
  { value: "hi", label: "हिंदी" },
];

const KEY = "lang";
const EVENT = "seekho-lang";
const valid = (v: string | null): v is LangChoice => v === "auto" || v === "en" || v === "hinglish" || v === "hi";

function subscribe(cb: () => void) {
  window.addEventListener("storage", cb);
  window.addEventListener(EVENT, cb);
  return () => { window.removeEventListener("storage", cb); window.removeEventListener(EVENT, cb); };
}
function read(): LangChoice {
  try { const v = localStorage.getItem(KEY); return valid(v) ? v : "auto"; } catch { return "auto"; }
}

/** The saved language choice, shared by every component, persisted across visits. */
export function useLangChoice(): [LangChoice, (l: LangChoice) => void] {
  const lang = useSyncExternalStore(subscribe, read, () => "auto" as LangChoice);
  const set = (l: LangChoice) => {
    try { localStorage.setItem(KEY, l); } catch {}
    window.dispatchEvent(new Event(EVENT));
  };
  return [lang, set];
}

/** Chat-side strings. Buttons that aren't part of the conversation stay in English. */
const STRINGS = {
  en: {
    hint: "I'm stuck, give me a hint", hintEcho: "I don't know",
    locate: "Which line went wrong? Tap it in your copy, or pick it here",
    stepEcho: (n: number) => `Step ${n}?`,
    explain: "Explain in your own words, in any language.", explainPh: "I think…",
    plug: "Try it with numbers", trying: (v: string) => `Trying ${v}`,
    doubtPh: "Any doubt? Ask Bhaiya…",
    askDoubt: "Stuck? Type a question", askPh: "e.g. which line should I look at?",
    picture: "Show me a picture", pictureEcho: "Can you show me with a picture?",
    choice: "Which one is true?", picked: (r: string) => `This one: ${r}`,
    twin: "Warm-up question", fix: (n: string) => `Rewrite step ${n} correctly`,
    final: "Now finish it. Write the next step or your final answer.",
    teach: "Roles flipped. Bhaiya is the student now. Is he right?", teachPh: "No bhaiya, because…", correctHim: "Correct him",
    send: "Send", check: "Check", testWith: "Your test",
    confirm: "Here's what I read. Fix any line I misread, but leave your own mistakes as they are. Those are what we're looking for.",
    ask: "Where did I go wrong?",
  },
  hinglish: {
    hint: "Pata nahi, hint do", hintEcho: "Pata nahi",
    locate: "Kaunsi line galat hai? Copy mein tap karo, ya yahan chuno",
    stepEcho: (n: number) => `Step ${n}?`,
    explain: "Apne shabdon mein samjhao, kisi bhi bhasha mein.", explainPh: "Mujhe lagta hai…",
    plug: "Numbers daal ke dekho", trying: (v: string) => `Try kiya: ${v}`,
    doubtPh: "Koi doubt? Bhaiya se poochho…",
    askDoubt: "Atke ho? Sawaal likho", askPh: "jaise: kaunsi line dekhun?",
    picture: "Picture se samjhao", pictureEcho: "Picture se samjhao na",
    choice: "Inmein se sach kaunsa hai?", picked: (r: string) => `Yeh wala: ${r}`,
    twin: "Warm-up sawaal", fix: (n: string) => `Step ${n} sahi se dobara likho`,
    final: "Ab poora karo. Agla step ya final answer likho.",
    teach: "Ab roles ulte. Bhaiya student hai. Kya woh sahi hai?", teachPh: "Nahi bhaiya, kyunki…", correctHim: "Sahi karo",
    send: "Bhejo", check: "Check", testWith: "Tumhara test",
    confirm: "Maine yeh padha. Koi line galat padhi ho toh theek kar do. Apni galtiyan waise hi rehne do, wahi toh dhoondhni hain.",
    ask: "Meri galti kahan hai?",
  },
  hi: {
    hint: "पता नहीं, hint दो", hintEcho: "पता नहीं",
    locate: "कौन सी line गलत है? Copy में tap करो, या यहाँ चुनो",
    stepEcho: (n: number) => `Step ${n}?`,
    explain: "अपने शब्दों में समझाओ, किसी भी भाषा में।", explainPh: "मुझे लगता है…",
    plug: "Numbers डालकर देखो", trying: (v: string) => `Try किया: ${v}`,
    doubtPh: "कोई doubt? भैया से पूछो…",
    askDoubt: "अटके हो? सवाल लिखो", askPh: "जैसे: कौन सी लाइन देखूँ?",
    picture: "चित्र से समझाओ", pictureEcho: "चित्र से समझाओ",
    choice: "इनमें से सच कौन सा है?", picked: (r: string) => `यह वाला: ${r}`,
    twin: "Warm-up सवाल", fix: (n: string) => `Step ${n} सही से दोबारा लिखो`,
    final: "अब पूरा करो। अगला step या final answer लिखो।",
    teach: "अब roles उल्टे। भैया student हैं। क्या वो सही हैं?", teachPh: "नहीं भैया, क्योंकि…", correctHim: "सही करो",
    send: "भेजो", check: "Check", testWith: "तुम्हारा test",
    confirm: "मैंने यह पढ़ा। कोई line गलत पढ़ी हो तो ठीक कर दो। अपनी गलतियाँ वैसे ही रहने दो, वही तो ढूँढनी हैं।",
    ask: "मेरी गलती कहाँ है?",
  },
} satisfies Record<Lang, unknown>;

export type Strings = (typeof STRINGS)["en"];
export const strings = (l: Lang): Strings => STRINGS[l];
