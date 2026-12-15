import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { keys } from "@/api/keys";

export function useResults(gameId: number) {
  return useQuery({
    queryKey: keys.results(gameId),
    queryFn: async () => {
      const { data, error, response } = await api.GET("/api/v1/games/{game_id}/results", {
        params: { path: { game_id: gameId } },
      });
      if (!response.ok || data === undefined) throw { ...error, status: response.status };
      return data;
    },
    staleTime: Infinity,
  });
}
