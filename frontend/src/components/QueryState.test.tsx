import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import QueryState from "./QueryState";

function Harness({ fn, empty }: { fn: () => Promise<string[]>; empty?: boolean }) {
  const query = useQuery({ queryKey: ["t"], queryFn: fn });
  return (
    <QueryState
      query={query}
      empty={empty ? { when: (d) => d.length === 0, message: "Nobody here" } : undefined}
    >
      {(data) => <p>{data.join(",")}</p>}
    </QueryState>
  );
}

function renderHarness(fn: () => Promise<string[]>, empty = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <Harness fn={fn} empty={empty} />
    </QueryClientProvider>,
  );
}

describe("QueryState", () => {
  it("shows a spinner, then the data", async () => {
    renderHarness(() => Promise.resolve(["a", "b"]));
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(await screen.findByText("a,b")).toBeInTheDocument();
  });

  it("shows the server detail and retries", async () => {
    let calls = 0;
    renderHarness(() =>
      ++calls === 1 ? Promise.reject({ detail: "Game not found" }) : Promise.resolve(["ok"]),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("Game not found");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("ok")).toBeInTheDocument();
  });

  it("shows the empty state only when asked to", async () => {
    renderHarness(() => Promise.resolve([]), true);
    expect(await screen.findByText("Nobody here")).toBeInTheDocument();
  });
});
