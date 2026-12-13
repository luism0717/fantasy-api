import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { api } from "@/api/client";

export function useCreateGame() {
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (numTeams: number) => {
      const { data, error, response } = await api.POST("/api/v1/games", {
        body: { num_teams: numTeams },
      });
      if (!response.ok || data === undefined) throw error;
      return data;
    },
    onSuccess: (data) => navigate(`/games/${data.game_id}`),
  });
}
