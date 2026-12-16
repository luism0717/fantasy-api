import { Navigate, Outlet, useLocation } from "react-router";
import QueryState from "@/components/QueryState";
import { useLogout } from "./useLogout";
import { useMe } from "./useMe";

export default function RequireAuth() {
  const { pathname, search } = useLocation();
  const me = useMe();
  const logout = useLogout();
  if ((me.error as { status?: number } | null)?.status === 401) {
    return <Navigate to={`/login?next=${encodeURIComponent(pathname + search)}`} replace />;
  }
  return (
    <QueryState query={me}>
      {({ username }) => (
        <>
          <header className="flex items-center justify-end gap-3 p-2 text-sm">
            <span>{username}</span>
            <button
              type="button"
              onClick={() => logout.mutate()}
              disabled={logout.isPending}
              className="underline disabled:opacity-50"
            >
              Log out
            </button>
          </header>
          <Outlet />
        </>
      )}
    </QueryState>
  );
}
