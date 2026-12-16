import { createBrowserRouter, Navigate } from "react-router";
import Login from "@/features/auth/Login";
import Register from "@/features/auth/Register";
import RequireAuth from "@/features/auth/RequireAuth";
import Draft from "@/features/draft/Draft";
import GameRedirect from "@/features/game-redirect/GameRedirect";
import NewGame from "@/features/new-game/NewGame";
import Team from "@/features/team/Team";
import Results from "@/features/results/Results";

export const routes = [
  { path: "/login", element: <Login /> },
  { path: "/register", element: <Register /> },
  {
    element: <RequireAuth />,
    children: [
      { path: "/", element: <Navigate to="/games/new" replace /> },
      { path: "/games/new", element: <NewGame /> },
      { path: "/games/:gameId", element: <GameRedirect /> },
      { path: "/games/:gameId/draft", element: <Draft /> },
      { path: "/games/:gameId/results", element: <Results /> },
      { path: "/games/:gameId/teams/:teamId", element: <Team /> },
      { path: "*", element: <p className="p-4">Not found</p> },
    ],
  },
];

export const router = createBrowserRouter(routes);
