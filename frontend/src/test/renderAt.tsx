import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { queryClient } from "@/api/client";
import { routes } from "@/router";
import { server } from "./server";

export function mockSignedIn() {
  server.use(
    http.get("*/api/v1/auth/me", () =>
      HttpResponse.json({ id: 1, username: "ann", email: "a@b.c" }),
    ),
  );
}

export function renderAt(path: string) {
  mockSignedIn();
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}
