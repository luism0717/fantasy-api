import QueryState from "@/components/QueryState";
import type { components } from "@/api/schema";
import { usePicks } from "./usePicks";

type Team = components["schemas"]["GameState"]["teams"][number];

export default function PickLog({
  gameId,
  teams,
  hideFrom = Infinity,
}: {
  gameId: number;
  teams: Team[];
  hideFrom?: number;
}) {
  const picks = usePicks(gameId);

  return (
    <section aria-label="Pick log">
      <h2 className="font-semibold">Pick log</h2>
      <QueryState query={picks} empty={{ when: (p) => p.length === 0, message: "No picks yet." }}>
        {(all) => (
          <ol className="space-y-1 text-sm">
            {all
              .filter((p) => p.pick_no < hideFrom)
              .map((p) => (
                <li key={p.pick_no}>
                  #{p.pick_no} {teams.find((t) => t.id === p.team_id)?.name}: {p.name} ({p.position}
                  , {p.season}) at {p.slot}
                </li>
              ))}
          </ol>
        )}
      </QueryState>
    </section>
  );
}
