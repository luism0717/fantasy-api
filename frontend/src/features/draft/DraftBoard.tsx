import QueryState from "@/components/QueryState";
import type { components } from "@/api/schema";
import { SLOTS } from "@/lib/slots";
import { usePicks } from "./usePicks";

type Team = components["schemas"]["GameState"]["teams"][number];

export default function DraftBoard({
  gameId,
  teams,
  hideFrom = Infinity,
  onClockTeamId,
}: {
  gameId: number;
  teams: Team[];
  hideFrom?: number;
  onClockTeamId?: number;
}) {
  const picks = usePicks(gameId);
  const columns = [...teams].sort((a, b) => a.draft_slot - b.draft_slot);
  const slotOf = new Map(columns.map((t) => [t.id, t.draft_slot]));

  return (
    <section aria-label="Draft board" className="overflow-x-auto">
      <h2 className="font-semibold">Draft board</h2>
      <QueryState query={picks}>
        {(all) => {
          const rows = all.filter((p) => p.pick_no < hideFrom);
          return (
            <table className="text-sm">
              <thead>
                <tr>
                  <th scope="col">Round</th>
                  {columns.map((t) => (
                    <th
                      key={t.id}
                      scope="col"
                      aria-current={t.id === onClockTeamId || undefined}
                      className={t.id === onClockTeamId ? "bg-yellow-200 px-2" : "px-2"}
                    >
                      {t.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {SLOTS.map((_, i) => {
                  const round = i + 1;
                  const inRound = rows.filter((p) => p.round === round);
                  // Workaround for #103: infer direction from picks made; remove when the API returns it.
                  const first = inRound.at(0);
                  const last = inRound.at(-1);
                  const arrow =
                    first && last && first !== last
                      ? (slotOf.get(first.team_id) ?? 0) < (slotOf.get(last.team_id) ?? 0)
                        ? "→"
                        : "←"
                      : "";
                  return (
                    <tr key={round}>
                      <th scope="row">
                        {round}{" "}
                        {arrow && (
                          <span
                            role="img"
                            aria-label={arrow === "→" ? "left to right" : "right to left"}
                          >
                            {arrow}
                          </span>
                        )}
                      </th>
                      {columns.map((t) => {
                        const p = inRound.find((x) => x.team_id === t.id);
                        return (
                          <td key={t.id} className="border px-2 py-1">
                            {p ? `#${p.pick_no} ${p.name} (${p.position})` : ""}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          );
        }}
      </QueryState>
    </section>
  );
}
