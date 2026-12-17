import { useMutation } from "@tanstack/react-query";
import { api, queryClient } from "@/api/client";

export function useLogout() {
  return useMutation({
    mutationFn: async () => {
      const { response } = await api.POST("/api/v1/auth/logout");
      if (!response.ok) throw new Error("Logout failed");
    },
    onSuccess: () => {
      queryClient.clear();
      location.assign("/login");
    },
  });
}
