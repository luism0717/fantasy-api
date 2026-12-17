type Page = { limit?: number; offset?: number };

export const keys = {
  me: ["me"] as const,
  games: (page: Page) => ["games", page] as const,
  game: (gameId: number) => ["game", gameId] as const,
  pool: (gameId: number, params: Page & Record<string, unknown>) =>
    ["game", gameId, "pool", params] as const,
  picks: (gameId: number) => ["game", gameId, "picks"] as const,
  team: (gameId: number, teamId: number) => ["game", gameId, "team", teamId] as const,
  results: (gameId: number) => ["game", gameId, "results"] as const,
};
