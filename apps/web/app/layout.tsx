import type { Metadata } from "next";
import { NavBar } from "@/components/NavBar";
import { QueryProvider } from "@/lib/query-client";
import "./globals.css";

export const metadata: Metadata = {
  title: "MIRAGE — Operator Console",
  description: "Model-independent agent continuity: experiment control and timeline inspection.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-graphite-950 font-mono text-sm text-gray-200">
        <QueryProvider>
          <NavBar />
          <div className="mx-auto max-w-6xl p-4">{children}</div>
        </QueryProvider>
      </body>
    </html>
  );
}
