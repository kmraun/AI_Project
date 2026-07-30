// developer: Arunkumar.G
// datetime: 2026-07-30 17:02:39
"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import {
  ChatCircleText,
  ChartLine,
  Stack,
  CrownSimple,
  List,
  X,
} from "@phosphor-icons/react/dist/ssr";
import { useRole } from "@/components/RoleContext";

const NAV_LINKS = [
  { href: "/", label: "Chat", icon: ChatCircleText, adminOnly: false },
  { href: "/monitoring", label: "Monitor", icon: ChartLine, adminOnly: true },
  { href: "/ingest", label: "Ingest", icon: Stack, adminOnly: true },
];

function RoleToggle({ role, setRole, className = "" }: { role: "user" | "admin"; setRole: (r: "user" | "admin") => void; className?: string }) {
  return (
    <div className={`seg ${className}`}>
      {(["user", "admin"] as const).map((opt) => (
        <label key={opt} className="seg-opt capitalize">
          <input type="radio" name="devseg" checked={role === opt} onChange={() => setRole(opt)} />
          {opt}
        </label>
      ))}
    </div>
  );
}

export default function Nav() {
  const pathname = usePathname();
  const { role, setRole } = useRole();
  const [menuOpen, setMenuOpen] = useState(false);

  const linkClass = (href: string) =>
    pathname === href ? "text-[var(--color-accent)]" : "";

  const visibleLinks = NAV_LINKS.filter((link) => !link.adminOnly || role === "admin");

  return (
    <div
      className="sticky top-0 z-50 flex items-center gap-[var(--space-4)] px-[var(--space-4)] py-[var(--space-3)]"
      style={{ borderBottom: "1px solid var(--color-divider)", background: "var(--color-bg)" }}
    >
      <span
        className="mr-auto text-[18px] transition-colors"
        style={{ fontFamily: "var(--font-heading)", fontWeight: "var(--font-heading-weight)" }}
      >
        <CrownSimple weight="duotone" className="mr-1.5 inline-block align-[-2px]" size={18} />
        Credit Card Rewards Agent
      </span>

      {/* Desktop nav */}
      <div className="hidden items-center gap-[var(--space-4)] md:flex">
        {visibleLinks.map((link) => {
          const Icon = link.icon;
          return (
            <Link
              key={link.href}
              href={link.href}
              className={`text-sm no-underline transition-colors hover:text-[var(--color-accent)] ${linkClass(link.href)}`}
            >
              <Icon weight="duotone" className="mr-1 inline-block align-[-2px]" size={16} />
              {link.label}
            </Link>
          );
        })}
        <RoleToggle role={role} setRole={setRole} className="ml-[var(--space-2)]" />
      </div>

      {/* Mobile hamburger — wrapper div carries the responsive Tailwind
          utility so it never competes in the same cascade layer as the
          unlayered .btn/.card classes on the elements inside it. */}
      <div className="md:hidden">
        <button
          aria-label={menuOpen ? "Close menu" : "Open menu"}
          onClick={() => setMenuOpen((v) => !v)}
          className="btn btn-ghost"
          style={{ padding: "6px" }}
        >
          {menuOpen ? <X size={20} /> : <List size={20} />}
        </button>

        {menuOpen && (
          <div
            className="card elev-lg absolute right-[var(--space-4)] top-full z-50 mt-2 flex flex-col gap-[var(--space-2)]"
            style={{ minWidth: "200px" }}
          >
            {visibleLinks.map((link) => {
              const Icon = link.icon;
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  onClick={() => setMenuOpen(false)}
                  className={`text-sm no-underline transition-colors hover:text-[var(--color-accent)] ${linkClass(link.href)}`}
                >
                  <Icon weight="duotone" className="mr-1.5 inline-block align-[-2px]" size={16} />
                  {link.label}
                </Link>
              );
            })}
            <RoleToggle role={role} setRole={setRole} className="mt-1" />
          </div>
        )}
      </div>
    </div>
  );
}
