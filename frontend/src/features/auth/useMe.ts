import { useQuery } from "@tanstack/react-query";
import { api } from "@/api/client";
import { keys } from "@/api/keys";

export function useMe() {
  return useQuery({
    queryKey: keys.me,
    queryFn: async () => {
      const { data, response } = await api.GET("/api/v1/auth/me");
      if (!response.ok || data === undefined) throw { status: response.status };
      return data;
    },
    retry: false,
    staleTime: Infinity,
  });
}
