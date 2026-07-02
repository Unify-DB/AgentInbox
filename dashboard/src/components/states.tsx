import { AlertCircle, Inbox as InboxIcon, Loader2 } from "lucide-react";

import { cn } from "@/lib/utils";

/** Centered spinner for loading states. */
export function Loading({ label = "Loading…", className }: { label?: string; className?: string }) {
  return (
    <div className={cn("flex items-center justify-center gap-2 py-12 text-muted-foreground", className)}>
      <Loader2 className="h-4 w-4 animate-spin" />
      <span className="text-sm">{label}</span>
    </div>
  );
}

/** Friendly empty state ("No messages yet" style). */
export function Empty({
  title,
  hint,
  className,
}: {
  title: string;
  hint?: string;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-2 py-14 text-center", className)}>
      <InboxIcon className="h-8 w-8 text-muted-foreground/60" />
      <p className="text-sm font-medium">{title}</p>
      {hint ? <p className="max-w-sm text-xs text-muted-foreground">{hint}</p> : null}
    </div>
  );
}

/** Error banner for failed loads. */
export function ErrorState({ message, className }: { message?: string; className?: string }) {
  return (
    <div
      className={cn(
        "flex items-center gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-red-300",
        className,
      )}
    >
      <AlertCircle className="h-4 w-4 shrink-0" />
      <span>{message || "Something went wrong."}</span>
    </div>
  );
}
