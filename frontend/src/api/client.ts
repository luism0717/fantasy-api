import { QueryClient } from "@tanstack/react-query";
import createClient, { type Middleware } from "openapi-fetch";
import { clearToken, getToken } from "@/features/auth/token";
import type { paths } from "./schema";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // A 404 won't change on retry; show "Not found" at once.
      retry: (failures, error) => (error as { status?: number }).status !== 404 && failures < 3,
    },
  },
});

const auth: Middleware = {
  onRequest({ request }) {
    const token = getToken();
    if (token) request.headers.set("Authorization", `Bearer ${token}`);
    return request;
  },
  onResponse({ request, response }) {
    // A 401 from the auth endpoints is a failed login/register; the form shows it.
    if (
      response.status === 401 &&
      getToken() &&
      !new URL(request.url).pathname.includes("/auth/")
    ) {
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
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    // FastAPI validation errors (422): a list of {loc, msg}; name the field.
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => {
        const field = d.loc?.at(-1);
        return typeof field === "string" ? `${field}: ${d.msg}` : d.msg;
      })
      .join("; ");
  }
  return "Something went wrong. Please try again.";
}
