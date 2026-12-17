import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterAll, afterEach, beforeAll } from "vitest";
import { server } from "./server";

// Patch fetch before api/client.ts captures it.
server.listen();
// jsdom has no matchMedia.
window.matchMedia = ((query: string) => ({
  matches: false,
  media: query,
})) as typeof window.matchMedia;
// Imported lazily so server.listen() patches fetch first.
const client = import("@/api/client");
beforeAll(async () => {
  const { queryClient } = await client;
  queryClient.setDefaultOptions({ queries: { retry: false } });
});
afterEach(async () => {
  const { queryClient } = await client;
  cleanup();
  await queryClient.cancelQueries();
  queryClient.clear();
  server.resetHandlers();
});
afterAll(() => server.close());
