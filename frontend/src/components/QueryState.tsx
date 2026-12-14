import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";
import EmptyState from "./EmptyState";
import ErrorMessage from "./ErrorMessage";
import Spinner from "./Spinner";

type Props<T> = {
  query: UseQueryResult<T>;
  children: (data: T) => ReactNode;
  empty?: { when: (data: T) => boolean; message: string };
};

export default function QueryState<T>({ query, children, empty }: Props<T>) {
  if (query.data === undefined) {
    if (query.isError) return <ErrorMessage error={query.error} onRetry={() => query.refetch()} />;
    return <Spinner />;
  }
  if (empty?.when(query.data)) return <EmptyState message={empty.message} />;
  return children(query.data);
}
