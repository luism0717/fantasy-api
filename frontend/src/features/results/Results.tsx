import { Link, Navigate, useParams } from "react-router";
import QueryState from "@/components/QueryState";
import { useGame } from "@/features/draft/useGame";
import type { components } from "@/api/schema";
import { useResults } from "./useResults";

type Results = components["schemas"]["ResultsResponse"];

const BRACKETS = [
  ["playoff", "Playoffs"],
  ["consolation", "Consolation"],
] as const;

function Brackets({
  matchups,
  names,
}: {
  matchups: Results["matchups"];
  names: Map<number, string>;
}) {
  return (
    <>
      {BRACKETS.map(([type, title]) => {
        const weeks = new Map<number, Results["matchups"]>();
        for (const m of matchups.filter((m) => m.round_type === type)) {
          weeks.set(m.week, [...(weeks.get(m.week) ?? []), m]);
        }
        return (
          <section key={type} aria-label={title} className="space-y-2">
            <h2 className="text-xl font-semibold">{title}</h2>
            {[...weeks].map(([week, games]) => (
              <div key={week}>
                <h3 className="font-medium">Week {week}</h3>
                <ul>
                  {games.map((m) => (
                    <li key={`${m.home_team_id}-${m.away_team_id}`}>
                      {names.get(m.home_team_id)} {(m.home_points ?? 0).toFixed(1)} –{" "}
                      {(m.away_points ?? 0).toFixed(1)} {names.get(m.away_team_id)}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </section>
        );
      })}
    </>
  );
}

function HumanWeeks({ weeks, names }: { weeks: Results["weeks"]; names: Map<number, string> }) {
  return (
    <section aria-label="Your weeks" className="space-y-2">
      <h2 className="text-xl font-semibold">Your weeks</h2>
      {weeks.map((w) => (
        <article key={w.week} aria-label={`Week ${w.week}`}>
          <h3 className="font-medium">
            Week {w.week} ({w.round_type}) vs {names.get(w.opponent_team_id)}:{" "}
            {(w.points ?? 0).toFixed(1)} – {(w.opponent_points ?? 0).toFixed(1)}
          </h3>
          <ul>
            {w.players.map((p) => (
              <li key={p.gsis_id}>
                {p.slot} {p.name} {p.points.toFixed(1)}
              </li>
            ))}
          </ul>
        </article>
      ))}
    </section>
  );
}

function ResultsBody({ gameId, names }: { gameId: number; names: Map<number, string> }) {
  const results = useResults(gameId);
  return (
    <QueryState query={results}>
      {({ champion_team_id, trophy_team_id, standings, matchups, weeks }) => (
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
              {/* the server returns standings in seed order */}
              {standings.map((team, i) => (
                <tr key={team.id}>
                  <td>{i + 1}</td>
                  <td>
                    <Link to={`/games/${gameId}/teams/${team.id}`} className="underline">
                      {team.name}
                    </Link>
                  </td>
                  <td>
                    {team.wins}-{team.losses}-{team.ties}
                  </td>
                  <td>{team.points_for.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Brackets matchups={matchups} names={names} />
          <HumanWeeks weeks={weeks} names={names} />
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
