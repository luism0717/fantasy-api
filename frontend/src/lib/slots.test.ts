import { expect, it } from "vitest";
import { SLOTS } from "./slots";

it("lists the nine slots in display order", () => {
  expect(SLOTS.map((s) => s.name)).toEqual([
    "QB",
    "RB1",
    "RB2",
    "WR1",
    "WR2",
    "TE",
    "FLEX1",
    "FLEX2",
    "K",
  ]);
});
