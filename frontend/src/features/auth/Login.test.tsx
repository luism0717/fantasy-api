import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { queryClient } from "@/api/client";
import { routes } from "@/router";
import { server } from "@/test/server";

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

async function logIn() {
  await userEvent.type(screen.getByLabelText("Username"), "ann");
  await userEvent.type(screen.getByLabelText("Password"), "password123");
  await userEvent.click(screen.getByRole("button", { name: "Log in" }));
}

describe("auth", () => {
  it("redirects to login with next when not signed in", async () => {
    server.use(http.get("*/api/v1/auth/me", () => new HttpResponse(null, { status: 401 })));
    const router = renderAt("/games/7/draft");
    await screen.findByRole("button", { name: "Log in" });
    expect(router.state.location.pathname).toBe("/login");
    expect(router.state.location.search).toBe("?next=%2Fgames%2F7%2Fdraft");
  });

  it("logs in and returns to next", async () => {
    server.use(
      http.post("*/api/v1/auth/login", async ({ request }) => {
        // FastAPI's OAuth2PasswordRequestForm rejects anything but a form body.
        if (request.headers.get("content-type") !== "application/x-www-form-urlencoded") {
          return HttpResponse.json({ detail: "expected form body" }, { status: 422 });
        }
        if (!request.headers.get("X-Requested-With")) {
          return HttpResponse.json({ detail: "missing CSRF header" }, { status: 403 });
        }
        return new HttpResponse(null, { status: 204 });
      }),
      http.get("*/api/v1/auth/me", () =>
        HttpResponse.json({ id: 1, username: "ann", email: "a@b.c" }),
      ),
    );
    const router = renderAt("/login?next=/games/7/nope");
    await logIn();
    await screen.findByText("Not found");
    expect(router.state.location.pathname).toBe("/games/7/nope");
  });

  it("logs out through the API and returns to login", async () => {
    const assign = vi.fn();
    vi.stubGlobal("location", { ...location, assign, origin: location.origin });
    let loggedOut = false;
    server.use(
      http.get("*/api/v1/auth/me", () =>
        HttpResponse.json({ id: 1, username: "ann", email: "a@b.c" }),
      ),
      http.post("*/api/v1/auth/logout", () => {
        loggedOut = true;
        return new HttpResponse(null, { status: 204 });
      }),
    );
    renderAt("/games/7/nope");
    await userEvent.click(await screen.findByRole("button", { name: "Log out" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/login"));
    expect(loggedOut).toBe(true);
    vi.unstubAllGlobals();
  });

  it("shows the server detail on bad credentials", async () => {
    server.use(
      http.post("*/api/v1/auth/login", () =>
        HttpResponse.json({ detail: "Incorrect username or password" }, { status: 401 }),
      ),
    );
    renderAt("/login");
    await logIn();
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect username or password");
  });

  it("does not redirect on a failed login", async () => {
    const assign = vi.fn();
    vi.stubGlobal("location", { ...location, assign, origin: location.origin });
    server.use(
      http.post("*/api/v1/auth/login", () =>
        HttpResponse.json({ detail: "Incorrect username or password" }, { status: 401 }),
      ),
    );
    renderAt("/login");
    await logIn();
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect username or password");
    expect(assign).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it("clears the cache and redirects on a 401 outside the auth endpoints", async () => {
    const assign = vi.fn();
    vi.stubGlobal("location", {
      ...location,
      assign,
      origin: location.origin,
      pathname: "/games/7",
      search: "",
    });
    server.use(http.get("*/api/v1/ping", () => new HttpResponse(null, { status: 401 })));
    const { api } = await import("@/api/client");
    queryClient.setQueryData(["me"], "cached");
    await api.GET("/api/v1/ping" as never);
    expect(queryClient.getQueryData(["me"])).toBeUndefined();
    expect(assign).toHaveBeenCalledWith("/login?next=%2Fgames%2F7");
    vi.unstubAllGlobals();
  });
});
