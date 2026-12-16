import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { keys } from "@/api/keys";

export function useTeamRoster(gameId: number, teamId: number) {
  return useQuery({
    queryKey: keys.team(gameId, teamId),
    queryFn: async () => {
      const { data, error, response } = await api.GET("/api/v1/games/{game_id}/teams/{team_id}", {
        params: { path: { game_id: gameId, team_id: teamId } },
      });
      if (!response.ok || data === undefined) throw { ...error, status: response.status };
      return data;
    },
  });
}
