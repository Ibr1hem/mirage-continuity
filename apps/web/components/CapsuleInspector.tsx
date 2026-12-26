import { JsonView } from "@/components/JsonView";
import { Tabs } from "@/components/Tabs";
import type { Capsule } from "@/lib/types";

function List({ items, empty }: { items: string[]; empty: string }) {
  if (items.length === 0) return <p className="text-xs text-gray-500">{empty}</p>;
  return (
    <ul className="flex flex-col gap-1 text-xs text-gray-300">
      {items.map((item, index) => (
        <li key={`${item}-${index}`} className="border-l-2 border-graphite-700 pl-2">
          {item}
        </li>
      ))}
    </ul>
  );
}

/** Spec section 40.3's seven tabs, over the capsule this task's most
 * recent handoff produced. */
export function CapsuleInspector({ capsule }: { capsule: Capsule }) {
  return (
    <Tabs
      testId="capsule-tabs"
      tabs={[
        {
          label: "Objective",
          content: (
            <div className="flex flex-col gap-2 text-xs text-gray-300">
              <p>{capsule.objective}</p>
              <p className="text-gray-500">Constraints</p>
              <List items={capsule.constraints} empty="No constraints recorded." />
            </div>
          ),
        },
        {
          label: "Plan",
          content: (
            <ul className="flex flex-col gap-1 text-xs">
              {capsule.plan_snapshot.steps.map((step) => (
                <li key={step.id} className="flex items-center justify-between border-b border-graphite-800 py-1">
                  <span className="text-gray-300">
                    <span className="text-gray-500">{step.type}</span> — {step.description}
                  </span>
                  <span
                    className={
                      capsule.completed_steps.includes(step.id) ? "text-verified" : "text-gray-500"
                    }
                  >
                    {capsule.completed_steps.includes(step.id) ? "done" : step.status}
                  </span>
                </li>
              ))}
            </ul>
          ),
        },
        {
          label: "Facts",
          content: (
            <div className="flex flex-col gap-3">
              <div>
                <p className="mb-1 text-xs text-gray-500">Verified facts</p>
                <List items={capsule.verified_facts} empty="None." />
              </div>
              <div>
                <p className="mb-1 text-xs text-gray-500">Assumptions</p>
                <List items={capsule.assumptions} empty="None." />
              </div>
            </div>
          ),
        },
        {
          label: "Effects",
          content: (
            <div className="flex flex-col gap-3">
              <div>
                <p className="mb-1 text-xs text-gray-500">Committed effects</p>
                <List items={capsule.committed_effects} empty="None." />
              </div>
              <div>
                <p className="mb-1 text-xs text-warning">Uncertain effects (frozen — no blind retry)</p>
                <List items={capsule.uncertain_effects} empty="None." />
              </div>
              <div>
                <p className="mb-1 text-xs text-gray-500">Pending actions</p>
                <List items={capsule.pending_actions} empty="None." />
              </div>
            </div>
          ),
        },
        {
          label: "Permissions",
          content: (
            <div className="flex flex-col gap-3">
              <div>
                <p className="mb-1 text-xs text-verified">Allowed action classes</p>
                <List items={capsule.allowed_action_classes} empty="None." />
              </div>
              <div>
                <p className="mb-1 text-xs text-conflict">Prohibited action classes</p>
                <List items={capsule.prohibited_action_classes} empty="None." />
              </div>
            </div>
          ),
        },
        {
          label: "Integrity",
          content: (
            <dl className="flex flex-col gap-2 text-xs">
              <div>
                <dt className="text-gray-500">Checkpoint hash</dt>
                <dd className="break-all text-gray-300">{capsule.checkpoint_hash}</dd>
              </div>
              <div>
                <dt className="text-gray-500">Parent capsule hash</dt>
                <dd className="break-all text-gray-300">{capsule.parent_capsule_hash ?? "(none — first capsule)"}</dd>
              </div>
              <div>
                <dt className="text-gray-500">Capsule hash</dt>
                <dd className="break-all text-gray-300">{capsule.capsule_hash}</dd>
              </div>
            </dl>
          ),
        },
        { label: "Raw JSON", content: <JsonView value={capsule} /> },
      ]}
    />
  );
}
