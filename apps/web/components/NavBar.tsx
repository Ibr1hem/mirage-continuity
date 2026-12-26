"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Launcher" },
  { href: "/experiments", label: "Experiments" },
  { href: "/system", label: "System" },
];

export function NavBar() {
  const pathname = usePathname();
  return (
    <nav className="flex items-center gap-1 border-b border-graphite-700 bg-graphite-900 px-4 py-2">
      <span className="mr-4 text-xs font-bold uppercase tracking-[0.2em] text-gray-500">
        MIRAGE
      </span>
      {LINKS.map((link) => {
        const active = link.href === "/" ? pathname === "/" : pathname.startsWith(link.href);
        return (
          <Link
            key={link.href}
            href={link.href}
            className={`px-3 py-1 text-xs uppercase tracking-wide ${
              active ? "bg-graphite-700 text-gray-100" : "text-gray-400 hover:text-gray-200"
            }`}
          >
            {link.label}
          </Link>
        );
      })}
    </nav>
  );
}
