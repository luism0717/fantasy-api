import { Link, Navigate, useParams } from "react-router";
import ErrorMessage from "@/components/ErrorMessage";
import QueryState from "@/components/QueryState";
import DraftBoard from "./DraftBoard";
import PickLog from "./PickLog";
import PoolTable from "./PoolTable";
import RosterPanel from "./RosterPanel";
import { useGame } from "./useGame";
import { useReroll } from "./useReroll";
import { useSimulate } from "./useSimulate";

export default function Draft() {
  const gameId = Number(useParams().gameId);
  const game = useGame(gameId);
  const reroll = useReroll(gameId);
  const simulate = useSimulate(gameId);

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-4">
      <QueryState query={game}>
        {({ status, current_pick, teams, rerolls_used, max_rerolls, human_team_id }) =>
          status === "complete" ? (
            <Navigate to={`/games/${gameId}/results`} replace />
          ) : (
            <>
              <header className="space-y-1">
                <h1 className="text-2xl font-semibold">Draft</h1>
                {current_pick ? (
                  <p>
                    Round {current_pick.round}, pick {current_pick.pick_no}:{" "}
                    {teams.find((t) => t.id === current_pick.team_id)?.name} on the clock. Season{" "}
                    {current_pick.season}.
                  </p>
                ) : (
                  <p>Draft complete.</p>
                )}
                <p className="text-sm">
                  Rerolls used: {rerolls_used} of {max_rerolls}
                </p>
                {current_pick && (
                  <button
                    type="button"
                    disabled={
                      current_pick.team_id !== human_team_id ||
                      rerolls_used >= max_rerolls ||
                      reroll.isPending
                    }
                    onClick={() => reroll.mutate()}
                    className="rounded border px-2 py-1 disabled:opacity-50"
                  >
                    Reroll season
                  </button>
                )}
                {reroll.isError && <ErrorMessage error={reroll.error} />}
              </header>
              {current_pick && (
                <PoolTable gameId={gameId} canPick={current_pick.team_id === human_team_id} />
              )}
              {status === "regular_season" && (
                <div className="space-y-1">
                  <button
                    type="button"
                    disabled={simulate.isPending}
                    onClick={() => simulate.mutate()}
                    className="rounded border px-2 py-1 disabled:opacity-50"
                  >
                    Simulate season
                  </button>
                  {simulate.isError && <ErrorMessage error={simulate.error} />}
                </div>
              )}
              <RosterPanel gameId={gameId} teamId={human_team_id} />
              <section aria-label="Teams">
                <h2 className="font-semibold">Teams</h2>
                <ul className="space-y-1 text-sm">
                  {teams.map((t) => (
                    <li key={t.id}>
                      <Link to={`/games/${gameId}/teams/${t.id}`} className="underline">
                        {t.name}
                      </Link>
                    </li>
                  ))}
                </ul>
              </section>
              <DraftBoard gameId={gameId} teams={teams} />
              <PickLog gameId={gameId} teams={teams} />
            </>
          )
        }
      </QueryState>
    </main>
  );
}
