import { QueryClient } from "@tanstack/react-query";
import createClient, { type Middleware } from "openapi-fetch";
import { clearToken, getToken } from "@/features/auth/token";
import type { paths } from "./schema";

export const queryClient = new QueryClient();

const auth: Middleware = {
  onRequest({ request }) {
    const token = getToken();
    if (token) request.headers.set("Authorization", `Bearer ${token}`);
    return request;
  },
  onResponse({ response }) {
    // Without a token a 401 is a failed login; the form shows it.
    if (response.status === 401 && getToken()) {
      clearToken();
      queryClient.clear();
      const next = encodeURIComponent(location.pathname + location.search);
      location.assign(`/login?next=${next}`);
    }
  },
};

export const api = createClient<paths>({ baseUrl: location.origin });
api.use(auth);

export function errorMessage(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong. Please try again.";
}
