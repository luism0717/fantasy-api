import { Link, useParams } from "react-router";
import EmptyState from "@/components/EmptyState";
import QueryState from "@/components/QueryState";
import { SLOTS } from "@/lib/slots";
import { useTeamRoster } from "@/features/draft/useTeamRoster";

export default function Team() {
  const gameId = Number(useParams().gameId);
  const teamId = Number(useParams().teamId);
  const roster = useTeamRoster(gameId, teamId);
  const errorStatus = (roster.error as { status?: number } | null)?.status;

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-4">
      <Link to={`/games/${gameId}`} className="text-sm underline">
        Back to game
      </Link>
      {errorStatus === 404 ? (
        <EmptyState message="Not found" />
      ) : (
        <QueryState query={roster}>
          {({ name, players }) => {
            const weeks = [
              ...new Set(players.flatMap((p) => Object.keys(p.weeks).map(Number))),
            ].sort((a, b) => a - b);
            return (
              <>
                <h1 className="text-2xl font-semibold">{name}</h1>
                <table className="w-full text-left text-sm">
                  <caption className="sr-only">Roster</caption>
                  <thead>
                    <tr>
                      <th>Slot</th>
                      <th>Player</th>
                      {weeks.map((w) => (
                        <th key={w}>{w}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {SLOTS.map(({ name: slot, label }) => {
                      const player = players.find((p) => p.slot === slot);
                      return (
                        <tr key={slot}>
                          <td>{label}</td>
                          <td>{player ? `${player.name} (${player.season})` : "Empty"}</td>
                          {weeks.map((w) => (
                            <td key={w}>{player?.weeks[w]?.toFixed(1)}</td>
                          ))}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </>
            );
          }}
        </QueryState>
      )}
    </main>
  );
}
