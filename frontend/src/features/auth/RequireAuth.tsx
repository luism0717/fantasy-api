import { Navigate, Outlet, useLocation } from "react-router";
import { getToken } from "./token";

export default function RequireAuth() {
  const { pathname, search } = useLocation();
  if (!getToken()) {
    return <Navigate to={`/login?next=${encodeURIComponent(pathname + search)}`} replace />;
  }
  return <Outlet />;
}
