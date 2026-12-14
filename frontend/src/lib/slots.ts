// Display order and labels only; the server owns which positions fit a slot.
export const SLOTS = [
  { name: "QB", label: "QB" },
  { name: "RB1", label: "RB 1" },
  { name: "RB2", label: "RB 2" },
  { name: "WR1", label: "WR 1" },
  { name: "WR2", label: "WR 2" },
  { name: "TE", label: "TE" },
  { name: "FLEX1", label: "Flex 1" },
  { name: "FLEX2", label: "Flex 2" },
  { name: "K", label: "K" },
] as const;
