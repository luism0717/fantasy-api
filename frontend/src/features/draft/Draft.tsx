import { type KeyboardEvent, useEffect, useState } from "react";
import { Link, Navigate, useParams } from "react-router";
import type { components } from "@/api/schema";
import ErrorMessage from "@/components/ErrorMessage";
import QueryState from "@/components/QueryState";
import DraftBoard from "./DraftBoard";
import PickLog from "./PickLog";
import PoolTable from "./PoolTable";
import RosterPanel from "./RosterPanel";
import { useGame } from "./useGame";
import { useReroll } from "./useReroll";
import { useSimulate } from "./useSimulate";

const REVEAL_MS = 800;
const TABS = ["Roster", "Pick log"] as const;

export default function Draft() {
  const gameId = Number(useParams().gameId);
  const game = useGame(gameId);
  const reroll = useReroll(gameId);
  const simulate = useSimulate(gameId);
  const [unrevealed, setUnrevealed] = useState<components["schemas"]["PickResponse"][]>([]);
  const replaying = unrevealed.length > 0;
  const [tab, setTab] = useState<(typeof TABS)[number]>("Roster");

  const onTabKey = (e: KeyboardEvent) => {
    const i = TABS.indexOf(tab);
    const to = {
      ArrowRight: (i + 1) % TABS.length,
      ArrowLeft: (i - 1 + TABS.length) % TABS.length,
      Home: 0,
      End: TABS.length - 1,
    }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    setTab(TABS[to]);
    document.getElementById(`tab-${to}`)?.focus();
  };

  useEffect(() => {
    if (!replaying) return;
    const timer = setTimeout(() => setUnrevealed((p) => p.slice(1)), REVEAL_MS);
    return () => clearTimeout(timer);
  }, [unrevealed, replaying]);

  useEffect(() => () => setUnrevealed([]), [gameId]);

  const onPicked = (picks: components["schemas"]["PickResponse"][]) => {
    const aiPicks = picks.filter((p) => p.team_id !== game.data?.human_team_id);
    if (aiPicks.length && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setUnrevealed(aiPicks);
    }
  };

  return (
    <main className="mx-auto max-w-7xl space-y-4 p-4">
      <QueryState query={game}>
        {({ status, current_pick, teams, rerolls_used, max_rerolls, human_team_id }) => {
          const clock = unrevealed.at(0) ?? current_pick;
          return status === "complete" ? (
            <Navigate to={`/games/${gameId}/results`} replace />
          ) : (
            <>
              <header className="space-y-1">
                <h1 className="text-2xl font-semibold">Draft</h1>
                {clock ? (
                  <p>
                    Round {clock.round}, pick {clock.pick_no}:{" "}
                    {teams.find((t) => t.id === clock.team_id)?.name} on the clock. Season{" "}
                    {clock.season}.
                  </p>
                ) : (
                  <p>Draft complete.</p>
                )}
                <p className="text-sm">
                  Rerolls used: {rerolls_used} of {max_rerolls}
                </p>
                {replaying && (
                  <button
                    type="button"
                    onClick={() => setUnrevealed([])}
                    className="rounded border px-2 py-1"
                  >
                    Skip
                  </button>
                )}
                {current_pick && (
                  <button
                    type="button"
                    disabled={
                      replaying ||
                      current_pick.team_id !== human_team_id ||
                      rerolls_used >= max_rerolls ||
                      reroll.isPending
                    }
                    onClick={() => reroll.mutate()}
                    className="rounded border px-2 py-1 disabled:opacity-50"
                  >
                    Reroll season
                  </button>
                )}
                {reroll.isError && <ErrorMessage error={reroll.error} />}
              </header>
              <div
                role="group"
                aria-label="Scrollable draft board"
                tabIndex={0}
                className="max-h-80 overflow-y-auto focus-visible:ring-2"
              >
                <DraftBoard
                  gameId={gameId}
                  teams={teams}
                  hideFrom={unrevealed.at(0)?.pick_no}
                  onClockTeamId={clock?.team_id}
                />
              </div>
              {status === "regular_season" && (
                <div className="space-y-1">
                  <button
                    type="button"
                    disabled={replaying || simulate.isPending}
                    onClick={() => simulate.mutate()}
                    className="rounded border px-2 py-1 disabled:opacity-50"
                  >
                    Simulate season
                  </button>
                  {simulate.isError && <ErrorMessage error={simulate.error} />}
                </div>
              )}
              <div className={`grid gap-4 ${current_pick ? "md:grid-cols-2" : ""}`}>
                {current_pick && (
                  <div className="min-w-0">
                    <PoolTable
                      gameId={gameId}
                      canPick={!replaying && current_pick.team_id === human_team_id}
                      onPicked={onPicked}
                    />
                  </div>
                )}
                <div className="min-w-0 space-y-2">
                  <div role="tablist" aria-label="Draft panels" className="flex gap-2">
                    {TABS.map((name, i) => (
                      <button
                        key={name}
                        type="button"
                        role="tab"
                        id={`tab-${i}`}
                        aria-selected={tab === name}
                        aria-controls={`tabpanel-${i}`}
                        tabIndex={tab === name ? 0 : -1}
                        onClick={() => setTab(name)}
                        onKeyDown={onTabKey}
                        className={`rounded border px-2 py-1 focus-visible:ring-2 ${tab === name ? "bg-gray-200 font-semibold" : ""}`}
                      >
                        {name}
                      </button>
                    ))}
                  </div>
                  {TABS.map((name, i) => (
                    <div
                      key={name}
                      role="tabpanel"
                      id={`tabpanel-${i}`}
                      aria-labelledby={`tab-${i}`}
                      hidden={tab !== name}
                    >
                      {name === "Roster" ? (
                        <RosterPanel gameId={gameId} teamId={human_team_id} />
                      ) : (
                        <PickLog
                          gameId={gameId}
                          teams={teams}
                          hideFrom={unrevealed.at(0)?.pick_no}
                        />
                      )}
                    </div>
                  ))}
                </div>
              </div>
              <section aria-label="Teams">
                <h2 className="font-semibold">Teams</h2>
                <ul className="space-y-1 text-sm">
                  {teams.map((t) => (
                    <li key={t.id}>
                      <Link to={`/games/${gameId}/teams/${t.id}`} className="underline">
                        {t.name}
                      </Link>
                    </li>
                  ))}
                </ul>
              </section>
            </>
          );
        }}
      </QueryState>
    </main>
  );
}
