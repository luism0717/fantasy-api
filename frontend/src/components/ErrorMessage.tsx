import { errorMessage } from "@/api/client";

export default function ErrorMessage({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-center gap-2 text-sm text-red-600">
      <span>{errorMessage(error)}</span>
      {onRetry && (
        <button type="button" onClick={onRetry} className="rounded border px-2 py-1">
          Try again
        </button>
      )}
    </div>
  );
}
