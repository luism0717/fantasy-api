import { createBrowserRouter, Navigate } from "react-router";
import Login from "@/features/auth/Login";
import Register from "@/features/auth/Register";
import RequireAuth from "@/features/auth/RequireAuth";

export const routes = [
  { path: "/login", element: <Login /> },
  { path: "/register", element: <Register /> },
  {
    element: <RequireAuth />,
    children: [
      { path: "/", element: <Navigate to="/games/new" replace /> },
      { path: "*", element: <p className="p-4">Not found</p> },
    ],
  },
];

export const router = createBrowserRouter(routes);
