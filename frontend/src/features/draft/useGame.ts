import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { keys } from "@/api/keys";

export function useGame(gameId: number) {
  return useQuery({
    queryKey: keys.game(gameId),
    queryFn: async () => {
      const { data, error, response } = await api.GET("/api/v1/games/{game_id}", {
        params: { path: { game_id: gameId } },
      });
      if (!response.ok || data === undefined) throw { ...error, status: response.status };
      return data;
    },
  });
}
