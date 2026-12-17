import { useState } from "react";
import type { components } from "@/api/schema";
import QueryState from "@/components/QueryState";
import ErrorMessage from "@/components/ErrorMessage";
import { usePick } from "./usePick";
import { POSITIONS, type Position, usePool } from "./usePool";

type Sort = NonNullable<Parameters<typeof usePool>[1]["sort"]>;
type Order = NonNullable<Parameters<typeof usePool>[1]["order"]>;

const PAGE_SIZE = 10;

export default function PoolTable({
  gameId,
  canPick,
  onPicked,
}: {
  gameId: number;
  canPick: boolean;
  onPicked: (picks: components["schemas"]["PickResponse"][]) => void;
}) {
  const [position, setPosition] = useState<Position | "">("");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<Sort>("fantasy_points");
  const [order, setOrder] = useState<Order>("desc");
  const [offset, setOffset] = useState(0);
  const pool = usePool(gameId, {
    position: position || undefined,
    q: q.trim() || undefined,
    sort,
    order,
    limit: PAGE_SIZE,
    offset,
  });
  const pick = usePick(gameId, onPicked);
  const go = (nextOffset: number) => {
    setOffset(nextOffset);
    pick.reset();
  };
  const sortBy = (column: Sort) => {
    const flip = order === "asc" ? "desc" : "asc";
    setOrder(column === sort ? flip : column === "fantasy_points" ? "desc" : "asc");
    setSort(column);
    go(0);
  };
  const sortHeader = (column: Sort, label: string) => (
    <th aria-sort={sort === column ? (order === "asc" ? "ascending" : "descending") : "none"}>
      <button type="button" onClick={() => sortBy(column)} className="font-semibold">
        {label}
      </button>
    </th>
  );
  const hasNext = (pool.data?.length ?? 0) === PAGE_SIZE;

  return (
    <section aria-label="Player pool" className="space-y-2">
      <h2 className="font-semibold">Player pool</h2>
      <div role="group" aria-label="Position" className="flex flex-wrap gap-1">
        {["", ...POSITIONS].map((p) => (
          <button
            key={p}
            type="button"
            aria-pressed={position === p}
            onClick={() => {
              setPosition(p as Position | "");
              go(0);
            }}
            className="rounded border px-2 py-1 text-sm aria-pressed:bg-gray-200"
          >
            {p || "All"}
          </button>
        ))}
      </div>
      {/* shortcut: one request per keystroke, debounce q if the pool query gets slow */}
      <input
        type="search"
        aria-label="Search players"
        placeholder="Search players"
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          go(0);
        }}
        className="w-full rounded border px-2 py-1 text-sm"
      />
      {pick.isError && <ErrorMessage error={pick.error} />}
      <QueryState
        query={pool}
        empty={{ when: (rows) => rows.length === 0, message: "No players." }}
      >
        {(rows) => (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left">
                {sortHeader("name", "Name")}
                {sortHeader("position", "Pos")}
                <th>Season</th>
                {sortHeader("fantasy_points", "Points")}
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.gsis_id}>
                  <td>{p.name}</td>
                  <td>{p.position}</td>
                  <td>{p.season}</td>
                  <td>{p.fantasy_points.toFixed(1)}</td>
                  <td>
                    <button
                      type="button"
                      aria-label={`Draft ${p.name}`}
                      disabled={!canPick || pick.isPending}
                      onClick={() => pick.mutate(p.gsis_id, { onSuccess: () => setOffset(0) })}
                      className="rounded border px-2 py-1 disabled:opacity-50"
                    >
                      Draft
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </QueryState>
      <div className="flex gap-2">
        <button
          type="button"
          disabled={offset === 0 || pool.isPlaceholderData}
          onClick={() => go(offset - PAGE_SIZE)}
          className="rounded border px-2 py-1 disabled:opacity-50"
        >
          Prev
        </button>
        <button
          type="button"
          disabled={!hasNext || pool.isPlaceholderData}
          onClick={() => go(offset + PAGE_SIZE)}
          className="rounded border px-2 py-1 disabled:opacity-50"
        >
          Next
        </button>
      </div>
    </section>
  );
}
