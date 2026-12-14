import { Navigate, useParams } from "react-router";
import EmptyState from "@/components/EmptyState";
import QueryState from "@/components/QueryState";
import { useGame } from "@/features/draft/useGame";

export default function GameRedirect() {
  const gameId = Number(useParams().gameId);
  const game = useGame(gameId);
  const errorStatus = (game.error as { status?: number } | null)?.status;

  if (errorStatus === 403 || errorStatus === 404) return <EmptyState message="Not found" />;
  return (
    <QueryState query={game}>
      {({ status }) => (
        <Navigate to={`/games/${gameId}/${status === "complete" ? "results" : "draft"}`} replace />
      )}
    </QueryState>
  );
}
