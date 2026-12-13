import { useMutation } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router";
import { api, queryClient } from "@/api/client";
import { setToken } from "./token";

export function useLogin() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = params.get("next");
  const target = next?.startsWith("/") && !next.startsWith("//") ? next : "/games/new";

  return useMutation({
    mutationFn: async (credentials: { username: string; password: string }) => {
      const { data, error, response } = await api.POST("/api/v1/auth/login", {
        body: { ...credentials, scope: "" },
        bodySerializer: ({ username, password }) => new URLSearchParams({ username, password }),
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
      });
      if (!response.ok || data === undefined) throw error;
      return data;
    },
    onSuccess: (data) => {
      setToken(data.access_token);
      queryClient.clear();
      navigate(target, { replace: true });
    },
  });
}
