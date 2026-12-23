import type { Metadata, Viewport } from "next";
import { Literata, Schibsted_Grotesk } from "next/font/google";

import { SiteHeader } from "@/components/site-header";
import { THEME_SCRIPT } from "@/components/theme-toggle";

import "./globals.css";
import { Providers } from "./providers";

const literata = Literata({ subsets: ["latin"], variable: "--font-literata", axes: ["opsz"] });
const schibsted = Schibsted_Grotesk({ subsets: ["latin"], variable: "--font-schibsted" });

export const metadata: Metadata = {
  title: { default: "Clausebook: contract answers you can check", template: "%s | Clausebook" },
  description:
    "Ask a question across a set of contracts. Every statement in the answer is tied to the exact passage in the source PDF, and checked against it before you see it.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#161f31" },
  ],
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${literata.variable} ${schibsted.variable}`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="flex min-h-dvh flex-col lg:h-dvh">
        <a
          href="#content"
          className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-paper focus:p-3"
        >
          Skip to content
        </a>
        <Providers>
          <SiteHeader />
          <main id="content" className="relative flex min-h-0 flex-1 flex-col lg:overflow-y-auto">
            {children}
          </main>
        </Providers>
      </body>
    </html>
  );
}
