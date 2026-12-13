import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { queryClient } from "@/api/client";
import { routes } from "@/router";
import { server } from "@/test/server";
import { getToken, setToken } from "./token";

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
  it("redirects to login with next when there is no token", () => {
    const router = renderAt("/games/7/draft");
    expect(router.state.location.pathname).toBe("/login");
    expect(router.state.location.search).toBe("?next=%2Fgames%2F7%2Fdraft");
  });

  it("logs in, stores the token and returns to next", async () => {
    server.use(
      http.post("*/api/v1/auth/login", async ({ request }) => {
        // FastAPI's OAuth2PasswordRequestForm rejects anything but a form body.
        if (request.headers.get("content-type") !== "application/x-www-form-urlencoded") {
          return HttpResponse.json({ detail: "expected form body" }, { status: 422 });
        }
        return HttpResponse.json({ access_token: "tok", token_type: "bearer" });
      }),
    );
    const router = renderAt("/login?next=/games/7/draft");
    await logIn();
    await screen.findByText("Not found");
    expect(getToken()).toBe("tok");
    expect(router.state.location.pathname).toBe("/games/7/draft");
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
    expect(getToken()).toBeNull();
  });

  it("keeps the login error when a stale token is present", async () => {
    const assign = vi.fn();
    vi.stubGlobal("location", { ...location, assign, origin: location.origin });
    setToken("stale");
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

  it("clears the token and redirects on a 401 when logged in", async () => {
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
    setToken("stale");
    queryClient.setQueryData(["me"], "cached");
    await api.GET("/api/v1/ping" as never);
    expect(getToken()).toBeNull();
    expect(queryClient.getQueryData(["me"])).toBeUndefined();
    expect(assign).toHaveBeenCalledWith("/login?next=%2Fgames%2F7");
    vi.unstubAllGlobals();
  });
});
