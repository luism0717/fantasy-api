import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/api/client";
import { keys } from "@/api/keys";
import type { components } from "@/api/schema";

type PickResponse = components["schemas"]["PickResponse"];

export function usePick(gameId: number, onPicked: (picks: PickResponse[]) => void) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (gsisId: string) => {
      const { data, error, response } = await api.POST("/api/v1/games/{game_id}/picks", {
        params: { path: { game_id: gameId } },
        body: { gsis_id: gsisId },
      });
      if (!response.ok || data === undefined) throw error;
      return data;
    },
    onSuccess: (data) => {
      onPicked(data.picks);
      return queryClient.invalidateQueries({ queryKey: keys.game(gameId) });
    },
  });
}
