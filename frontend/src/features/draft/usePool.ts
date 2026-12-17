import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { keys } from "@/api/keys";
import type { paths } from "@/api/schema";

type PoolQuery = NonNullable<paths["/api/v1/games/{game_id}/pool"]["get"]["parameters"]["query"]>;
export type Position = NonNullable<PoolQuery["position"]>;
export const POSITIONS = [
  "QB",
  "RB",
  "WR",
  "TE",
  "FLEX",
  "K",
] as const satisfies readonly Position[];

type PoolParams = Pick<PoolQuery, "position" | "q" | "sort" | "order"> & {
  limit: number;
  offset: number;
};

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
