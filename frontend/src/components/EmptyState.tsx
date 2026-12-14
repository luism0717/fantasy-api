export default function EmptyState({ message }: { message: string }) {
  return <p className="p-4 text-sm text-muted-foreground">{message}</p>;
}
