import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { keys } from "@/api/keys";

export const POSITIONS = ["QB", "RB", "WR", "TE", "K"] as const;
export type Position = (typeof POSITIONS)[number];

type PoolParams = { position?: Position; limit: number; offset: number };

export function usePool(gameId: number, params: PoolParams) {
  return useQuery({
    queryKey: keys.pool(gameId, params),
    queryFn: async () => {
      const { data, error, response } = await api.GET("/api/v1/games/{game_id}/pool", {
        params: {
          path: { game_id: gameId },
          query: params,
        },
      });
      if (!response.ok || data === undefined) throw error;
      return data;
    },
    placeholderData: keepPreviousData,
  });
}
