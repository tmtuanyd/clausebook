"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { ThemeToggle } from "./theme-toggle";

const pages = [
  { href: "/", label: "Ask" },
  { href: "/review", label: "Review" },
  { href: "/contracts", label: "Contracts" },
  { href: "/evaluation", label: "Evaluation" },
  { href: "/connect", label: "Connect" },
] as const;

export function SiteHeader() {
  const pathname = usePathname();
  return (
    <header className="z-20 flex flex-wrap items-center gap-x-8 border-b border-rule bg-paper px-5 lg:h-14 lg:px-8">
      <Link href="/" className="py-2 font-serif text-lg font-semibold tracking-tight">
        <span className="marked">Clause</span>book
      </Link>
      <nav
        aria-label="Main"
        className="order-last -mx-2 flex w-full lg:order-none lg:mx-0 lg:h-full lg:w-auto lg:gap-1"
      >
        {pages.map(({ href, label }) => {
          const isCurrent = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              aria-current={isCurrent ? "page" : undefined}
              className={`relative flex min-h-10 items-center px-2 text-sm transition-colors lg:px-3 ${
                isCurrent
                  ? "font-semibold after:absolute after:inset-x-2 after:-bottom-px after:h-0.5 after:bg-ink lg:after:inset-x-3"
                  : "text-ink-soft hover:text-ink"
              }`}
            >
              {label}
            </Link>
          );
        })}
      </nav>
      <div className="ml-auto">
        <ThemeToggle />
      </div>
    </header>
  );
}
