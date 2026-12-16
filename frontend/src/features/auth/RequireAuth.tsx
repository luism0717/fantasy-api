import { Navigate, Outlet, useLocation } from "react-router";
import QueryState from "@/components/QueryState";
import { useMe } from "./useMe";

export default function RequireAuth() {
  const { pathname, search } = useLocation();
  const me = useMe();
  if ((me.error as { status?: number } | null)?.status === 401) {
    return <Navigate to={`/login?next=${encodeURIComponent(pathname + search)}`} replace />;
  }
  return <QueryState query={me}>{() => <Outlet />}</QueryState>;
}
