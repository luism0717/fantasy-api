import { useState } from "react";
import type { components } from "@/api/schema";
import QueryState from "@/components/QueryState";
import ErrorMessage from "@/components/ErrorMessage";
import { usePick } from "./usePick";
import { POSITIONS, type Position, usePool } from "./usePool";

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
  const [offset, setOffset] = useState(0);
  const pool = usePool(gameId, { position: position || undefined, limit: PAGE_SIZE, offset });
  const pick = usePick(gameId);
  const go = (nextPosition: Position | "", nextOffset: number) => {
    setPosition(nextPosition);
    setOffset(nextOffset);
    pick.reset();
  };
  const hasNext = (pool.data?.length ?? 0) === PAGE_SIZE;

  return (
    <section aria-label="Player pool" className="space-y-2">
      <h2 className="font-semibold">Player pool</h2>
      <label className="block text-sm">
        Position
        <select
          value={position}
          onChange={(e) => go(e.target.value as Position | "", 0)}
          className="ml-2 rounded border px-2 py-1"
        >
          <option value="">All</option>
          {POSITIONS.map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
      </label>
      {pick.isError && <ErrorMessage error={pick.error} />}
      <QueryState
        query={pool}
        empty={{ when: (rows) => rows.length === 0, message: "No players." }}
      >
        {(rows) => (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left">
                <th>Name</th>
                <th>Pos</th>
                <th>Points</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.gsis_id}>
                  <td>{p.name}</td>
                  <td>{p.position}</td>
                  <td>{p.fantasy_points.toFixed(1)}</td>
                  <td>
                    <button
                      type="button"
                      aria-label={`Draft ${p.name}`}
                      disabled={!canPick || pick.isPending}
                      onClick={() =>
                        pick.mutate(p.gsis_id, {
                          onSuccess: (r) => {
                            setOffset(0);
                            onPicked(r.picks);
                          },
                        })
                      }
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
          onClick={() => go(position, offset - PAGE_SIZE)}
          className="rounded border px-2 py-1 disabled:opacity-50"
        >
          Prev
        </button>
        <button
          type="button"
          disabled={!hasNext || pool.isPlaceholderData}
          onClick={() => go(position, offset + PAGE_SIZE)}
          className="rounded border px-2 py-1 disabled:opacity-50"
        >
          Next
        </button>
      </div>
    </section>
  );
}
