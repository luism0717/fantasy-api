import { Navigate, useParams } from "react-router";
import QueryState from "@/components/QueryState";
import { useGame } from "@/features/draft/useGame";
import { useResults } from "./useResults";

function ResultsBody({ gameId, names }: { gameId: number; names: Map<number, string> }) {
  const results = useResults(gameId);
  return (
    <QueryState query={results}>
      {({ champion_team_id, trophy_team_id, standings }) => (
        <>
          <header className="space-y-1">
            <h1 className="text-2xl font-semibold">Results</h1>
            <p>Champion: {names.get(champion_team_id)}</p>
            <p>Trophy: {names.get(trophy_team_id)}</p>
          </header>
          <table className="w-full text-left">
            <caption className="sr-only">Standings</caption>
            <thead>
              <tr>
                <th>Seed</th>
                <th>Team</th>
                <th>W-L-T</th>
                <th>PF</th>
              </tr>
            </thead>
            <tbody>
              {standings.map((team, i) => (
                <tr key={team.id}>
                  <td>{i + 1}</td>
                  <td>{team.name}</td>
                  <td>
                    {team.wins}-{team.losses}-{team.ties}
                  </td>
                  <td>{team.points_for.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </QueryState>
  );
}

export default function Results() {
  const gameId = Number(useParams().gameId);
  const game = useGame(gameId);

  return (
    <main className="mx-auto max-w-3xl space-y-4 p-4">
      <QueryState query={game}>
        {({ status, teams }) =>
          status === "complete" ? (
            <ResultsBody gameId={gameId} names={new Map(teams.map((t) => [t.id, t.name]))} />
          ) : (
            <Navigate to={`/games/${gameId}/draft`} replace />
          )
        }
      </QueryState>
    </main>
  );
}
