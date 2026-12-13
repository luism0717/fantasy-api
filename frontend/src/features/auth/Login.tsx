import { type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { errorMessage } from "@/api/client";
import { useLogin } from "./useLogin";

export default function Login() {
  const login = useLogin();
  const [params] = useSearchParams();

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    login.mutate({
      username: String(form.get("username")),
      password: String(form.get("password")),
    });
  }

  return (
    <main className="mx-auto mt-24 max-w-sm space-y-4 p-4">
      <h1 className="text-2xl font-semibold">Log in</h1>
      <form onSubmit={onSubmit} className="space-y-3">
        <label className="block text-sm">
          Username
          <input
            name="username"
            required
            autoComplete="username"
            className="mt-1 w-full rounded border px-2 py-1"
          />
        </label>
        <label className="block text-sm">
          Password
          <input
            name="password"
            type="password"
            required
            autoComplete="current-password"
            className="mt-1 w-full rounded border px-2 py-1"
          />
        </label>
        {login.isError && (
          <p role="alert" className="text-sm text-red-600">
            {errorMessage(login.error)}
          </p>
        )}
        <button
          type="submit"
          disabled={login.isPending}
          className="w-full rounded bg-primary px-3 py-2 text-primary-foreground disabled:opacity-50"
        >
          Log in
        </button>
      </form>
      <p className="text-sm">
        No account?{" "}
        <Link to={`/register?${params}`} className="underline">
          Register
        </Link>
      </p>
    </main>
  );
}
