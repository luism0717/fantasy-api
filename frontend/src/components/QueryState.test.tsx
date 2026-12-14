import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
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

  it("keeps showing loaded data when a background refetch fails", async () => {
    let calls = 0;
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    function Refetching() {
      const query = useQuery({
        queryKey: ["t"],
        queryFn: () => (++calls === 1 ? Promise.resolve(["kept"]) : Promise.reject(new Error("x"))),
      });
      return (
        <>
          <button onClick={() => query.refetch()}>refetch</button>
          <QueryState query={query}>{(data) => <p>{data.join(",")}</p>}</QueryState>
        </>
      );
    }
    render(
      <QueryClientProvider client={client}>
        <Refetching />
      </QueryClientProvider>,
    );
    await screen.findByText("kept");
    await userEvent.click(screen.getByRole("button", { name: "refetch" }));
    await waitFor(() => expect(calls).toBe(2));
    expect(screen.getByText("kept")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows the empty state only when asked to", async () => {
    renderHarness(() => Promise.resolve([]), true);
    expect(await screen.findByText("Nobody here")).toBeInTheDocument();
  });
});
