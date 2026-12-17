import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono, Hind, Kalam } from "next/font/google";
import "./globals.css";

// Geist: a neutral UI face. Hind: Devanagari fallback for Hindi.
// Kalam: an Indian handwriting face, used only for the student's own copy. Mono: behind-the-scenes data.
const display = Geist({ variable: "--font-display", subsets: ["latin"] });
const body = Hind({ variable: "--font-body", subsets: ["latin", "devanagari"], weight: ["400", "500", "600"] });
const hand = Kalam({ variable: "--font-hand", subsets: ["latin", "devanagari"], weight: ["400", "700"] });
const mono = Geist_Mono({ variable: "--font-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Seekho AI · Find where your maths went wrong",
  description: "Upload your Class 10 maths working. Instead of the answer, find the exact line where your thinking slipped, and fix it yourself.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#0E0E10" };

// Applies the saved theme before the first paint, so a light-mode user never sees a dark flash.
const themeScript = `(function(){try{var t=localStorage.getItem("theme");if(t==="light"||t==="dark")document.documentElement.setAttribute("data-theme",t)}catch(e){}})()`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning
      className={`${display.variable} ${body.variable} ${hand.variable} ${mono.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
