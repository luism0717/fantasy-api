import { useMutation } from "@tanstack/react-query";
import { type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api, errorMessage } from "@/api/client";
import { useLogin } from "./useLogin";

interface Registration {
  username: string;
  email: string;
  password: string;
}

export default function Register() {
  const login = useLogin();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const register = useMutation({
    mutationFn: async (body: Registration) => {
      const { error, response } = await api.POST("/api/v1/auth/register", { body });
      if (!response.ok) throw error;
    },
    onSuccess: (_, { username, password }) =>
      login.mutate({ username, password }, { onError: () => navigate(`/login?${params}`) }),
  });
  const failure = register.error ?? login.error;
  const pending = register.isPending || login.isPending;

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    register.mutate({
      username: String(form.get("username")),
      email: String(form.get("email")),
      password: String(form.get("password")),
    });
  }

  return (
    <main className="mx-auto mt-24 max-w-sm space-y-4 p-4">
      <h1 className="text-2xl font-semibold">Register</h1>
      <form onSubmit={onSubmit} className="space-y-3">
        <label className="block text-sm">
          Username
          <input
            name="username"
            required
            minLength={3}
            maxLength={50}
            autoComplete="username"
            className="mt-1 w-full rounded border px-2 py-1"
          />
        </label>
        <label className="block text-sm">
          Email
          <input
            name="email"
            type="email"
            required
            autoComplete="email"
            className="mt-1 w-full rounded border px-2 py-1"
          />
        </label>
        <label className="block text-sm">
          Password
          <input
            name="password"
            type="password"
            required
            minLength={8}
            maxLength={72}
            autoComplete="new-password"
            className="mt-1 w-full rounded border px-2 py-1"
          />
        </label>
        {failure && (
          <p role="alert" className="text-sm text-red-600">
            {errorMessage(failure)}
          </p>
        )}
        <button
          type="submit"
          disabled={pending}
          className="w-full rounded bg-primary px-3 py-2 text-primary-foreground disabled:opacity-50"
        >
          Register
        </button>
      </form>
      <p className="text-sm">
        Have an account?{" "}
        <Link to={`/login?${params}`} className="underline">
          Log in
        </Link>
      </p>
    </main>
  );
}
