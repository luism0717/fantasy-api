import QueryState from "@/components/QueryState";
import type { components } from "@/api/schema";
import { usePicks } from "./usePicks";

type Team = components["schemas"]["GameState"]["teams"][number];

export default function PickLog({ gameId, teams }: { gameId: number; teams: Team[] }) {
  const picks = usePicks(gameId);

  return (
    <section aria-label="Pick log">
      <h2 className="font-semibold">Pick log</h2>
      <QueryState query={picks} empty={{ when: (p) => p.length === 0, message: "No picks yet." }}>
        {(rows) => (
          <ol className="space-y-1 text-sm">
            {rows.map((p) => (
              <li key={p.pick_no}>
                #{p.pick_no} {teams.find((t) => t.id === p.team_id)?.name}: {p.name} ({p.position},{" "}
                {p.season}) at {p.slot}
              </li>
            ))}
          </ol>
        )}
      </QueryState>
    </section>
  );
}
