import { createBrowserRouter, Navigate } from "react-router";
import Login from "@/features/auth/Login";
import Register from "@/features/auth/Register";
import RequireAuth from "@/features/auth/RequireAuth";
import NewGame from "@/features/new-game/NewGame";

export const routes = [
  { path: "/login", element: <Login /> },
  { path: "/register", element: <Register /> },
  {
    element: <RequireAuth />,
    children: [
      { path: "/", element: <Navigate to="/games/new" replace /> },
      { path: "/games/new", element: <NewGame /> },
      // Placeholder until #45 adds the redirect to the draft or results screen.
      {
        path: "/games/:gameId",
        element: <p className="p-4">Game created. The draft screen is coming.</p>,
      },
      { path: "*", element: <p className="p-4">Not found</p> },
    ],
  },
];

export const router = createBrowserRouter(routes);
