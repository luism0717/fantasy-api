export const keys = {
  game: (gameId: number) => ["game", gameId] as const,
  pool: (gameId: number, params: { position?: string; limit?: number; offset?: number }) =>
    ["game", gameId, "pool", params] as const,
  team: (gameId: number, teamId: number) => ["game", gameId, "team", teamId] as const,
  results: (gameId: number) => ["game", gameId, "results"] as const,
};
