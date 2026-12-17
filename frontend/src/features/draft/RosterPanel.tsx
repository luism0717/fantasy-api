import QueryState from "@/components/QueryState";
import { SLOTS } from "@/lib/slots";
import { useTeamRoster } from "./useTeamRoster";

export default function RosterPanel({ gameId, teamId }: { gameId: number; teamId: number }) {
  const roster = useTeamRoster(gameId, teamId);

  return (
    <section aria-label="My roster">
      <h2 className="font-semibold">My roster</h2>
      <QueryState query={roster}>
        {({ players }) => (
          <ul className="space-y-1">
            {SLOTS.map(({ name, label }) => {
              const player = players.find((p) => p.slot === name);
              return (
                <li key={name} className="flex gap-2 text-sm">
                  <span className="w-14 font-medium">{label}</span>
                  {player ? (
                    <span>
                      {player.name} ({player.season})
                    </span>
                  ) : (
                    <span className="italic text-gray-600">Open</span>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </QueryState>
    </section>
  );
}
