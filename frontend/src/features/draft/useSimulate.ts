import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/api/client";
import { keys } from "@/api/keys";

export function useSimulate(gameId: number) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      const { data, error, response } = await api.POST("/api/v1/games/{game_id}/simulate", {
        params: { path: { game_id: gameId } },
      });
      if (!response.ok || data === undefined) throw error;
      return data;
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: keys.game(gameId) }),
  });
}
