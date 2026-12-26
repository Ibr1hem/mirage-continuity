"use client";

import { useState, type ReactNode } from "react";

export function Tabs({
  tabs,
  testId,
}: {
  tabs: { label: string; content: ReactNode }[];
  testId?: string;
}) {
  const [active, setActive] = useState(0);
  const activeTab = tabs[active];
  return (
    <div>
      <div data-testid={testId} className="flex flex-wrap gap-1 border-b border-graphite-700">
        {tabs.map((tab, index) => (
          <button
            key={tab.label}
            onClick={() => setActive(index)}
            className={`px-3 py-1.5 text-xs uppercase tracking-wide ${
              index === active
                ? "border-b-2 border-cloud text-gray-100"
                : "text-gray-500 hover:text-gray-300"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="pt-3">{activeTab?.content}</div>
    </div>
  );
}
