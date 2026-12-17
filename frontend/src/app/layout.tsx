import type { Metadata, Viewport } from "next";
import { Hind, JetBrains_Mono, Kalam, Lexend } from "next/font/google";
import "./globals.css";

// Lexend: geometric, built for reading fluency (headings + UI). Hind: Devanagari fallback for Hindi.
// Kalam: an Indian handwriting face, used only for the student's own lines. Mono: behind-the-scenes data.
const display = Lexend({ variable: "--font-display", subsets: ["latin"], weight: ["300", "400", "500", "600", "700", "800"] });
const body = Hind({ variable: "--font-body", subsets: ["latin", "devanagari"], weight: ["400", "500", "600"] });
const hand = Kalam({ variable: "--font-hand", subsets: ["latin", "devanagari"], weight: ["400", "700"] });
const mono = JetBrains_Mono({ variable: "--font-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Seekho AI · Galti kahan hui?",
  description: "Upload your Class 10 maths working. Instead of the answer, find the exact line where your thinking slipped, and fix it yourself.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#0C0B11" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${hand.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
