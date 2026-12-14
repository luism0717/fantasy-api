import { useParams } from "react-router";
import QueryState from "@/components/QueryState";
import PoolTable from "./PoolTable";
import RosterPanel from "./RosterPanel";
import { useGame } from "./useGame";

export default function Draft() {
  const gameId = Number(useParams().gameId);
  const game = useGame(gameId);

  return (
    <main className="mx-auto max-w-3xl space-y-4 p-4">
      <QueryState query={game}>
        {({ current_pick, teams, rerolls_used, human_team_id }) => (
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
              <p className="text-sm">Rerolls used: {rerolls_used}</p>
            </header>
            {current_pick && (
              <PoolTable gameId={gameId} canPick={current_pick.team_id === human_team_id} />
            )}
            <RosterPanel gameId={gameId} teamId={human_team_id} />
          </>
        )}
      </QueryState>
    </main>
  );
}
