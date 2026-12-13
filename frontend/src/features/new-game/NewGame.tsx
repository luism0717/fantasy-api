import { type FormEvent } from "react";
import { errorMessage } from "@/api/client";
import { useCreateGame } from "./useCreateGame";

const TEAM_COUNTS = Array.from({ length: 9 }, (_, i) => i + 4);

export default function NewGame() {
  const createGame = useCreateGame();

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    createGame.mutate(Number(form.get("num_teams")));
  }

  return (
    <main className="mx-auto mt-24 max-w-sm space-y-4 p-4">
      <h1 className="text-2xl font-semibold">New game</h1>
      <form onSubmit={onSubmit} className="space-y-3">
        <label className="block text-sm">
          Number of teams
          <select
            name="num_teams"
            defaultValue={8}
            className="mt-1 w-full rounded border px-2 py-1"
          >
            {TEAM_COUNTS.map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        {createGame.isError && (
          <p role="alert" className="text-sm text-red-600">
            {errorMessage(createGame.error)}
          </p>
        )}
        <button
          type="submit"
          disabled={createGame.isPending}
          className="w-full rounded bg-primary px-3 py-2 text-primary-foreground disabled:opacity-50"
        >
          {createGame.isPending ? "Creating..." : "Start game"}
        </button>
      </form>
    </main>
  );
}
