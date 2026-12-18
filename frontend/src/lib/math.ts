const SUP: Record<string, string> = { "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹" };

/** Display-only prettifier: x^2 -> x², sqrt(40) -> √(40), a_10 -> a₁₀-ish, * -> ·. */
export function pretty(s: string): string {
  return s
    .replace(/\^(\d+)/g, (_, d: string) => d.split("").map((c) => SUP[c] ?? c).join(""))
    .replace(/sqrt/g, "√")
    .replace(/\*\*/g, "^")
    .replace(/(\d)\s*\*\s*(\d)/g, "$1 × $2")
    .replace(/\*/g, "")
    .replace(/\+\/-|\+-/g, "±")
    .replace(/_(\w+)/g, (_, sub: string) => sub.split("").map((c) => "₀₁₂₃₄₅₆₇₈₉"[Number(c)] ?? c).join(""))
    .replace(/=>/g, "⇒").replace(/!=/g, "≠").replace(/>=/g, "≥").replace(/<=/g, "≤")
    // A minus sign, except the hyphen inside a word ("zero-product", "nth-term").
    .replace(/-/g, (m: string, at: number, all: string) =>
      /[A-Za-z]{2}$/.test(all.slice(Math.max(0, at - 2), at)) && /^[A-Za-z]{2}/.test(all.slice(at + 1, at + 3)) ? m : "−");
}

/** For chat text: only touch unambiguous maths (powers, roots), never hyphens in words. */
export function prettyText(s: string): string {
  return s
    .replace(/\s=>\s/g, " ⇒ ").replace(/\s!=\s/g, " ≠ ")
    .replace(/\^(\d+)/g, (_, d: string) => d.split("").map((c) => SUP[c] ?? c).join(""))
    .replace(/sqrt\(/g, "√(");
}

/** For editable fields: only rewrites the backend reverses exactly (^2 ^3 ^4 -> ²³⁴, sqrt -> √). */
export function prettyEdit(s: string): string {
  return s.replace(/\^([234])(?!\d)/g, (_, d: string) => SUP[d]).replace(/sqrt/g, "√");
}
