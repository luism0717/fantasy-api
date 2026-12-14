import { Navigate, useParams } from "react-router";
import EmptyState from "@/components/EmptyState";
import QueryState from "@/components/QueryState";
import { useGame } from "@/features/draft/useGame";

export default function GameRedirect() {
  const gameId = Number(useParams().gameId);
  const game = useGame(gameId);
  const status = (game.error as { status?: number } | null)?.status;

  if (status === 403 || status === 404) return <EmptyState message="Not found" />;
  return (
    <QueryState query={game}>
      {({ status }) => (
        <Navigate to={`/games/${gameId}/${status === "complete" ? "results" : "draft"}`} replace />
      )}
    </QueryState>
  );
}
