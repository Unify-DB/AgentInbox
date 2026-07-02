"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import useSWR from "swr";
import { ArrowLeft, Loader2, Send } from "lucide-react";

import { Empty, ErrorState, Loading } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { useLiveEvents } from "@/components/use-live-events";
import { apiPost, fetcher } from "@/lib/fetcher";
import type { ThreadDetail } from "@/lib/types";
import { cn, formatFull } from "@/lib/utils";

export default function ThreadPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { data, error, isLoading, mutate } = useSWR<ThreadDetail>(`threads/${id}`, fetcher);

  const [text, setText] = React.useState("");
  const [sending, setSending] = React.useState(false);
  const [replyError, setReplyError] = React.useState<string | null>(null);

  useLiveEvents(
    React.useCallback(
      (event) => {
        if (event.thread_id === id) mutate();
      },
      [id, mutate],
    ),
  );

  // The API replies to a specific inbound message, preserving threading.
  const latestInbound = React.useMemo(
    () => [...(data?.messages ?? [])].reverse().find((m) => m.direction === "inbound"),
    [data],
  );

  async function sendReply(e: React.FormEvent) {
    e.preventDefault();
    if (!latestInbound || !text.trim()) return;
    setSending(true);
    setReplyError(null);
    try {
      await apiPost(`messages/${latestInbound.id}/reply`, { text: text.trim() });
      setText("");
      mutate();
    } catch (err) {
      setReplyError(err instanceof Error ? err.message : "Failed to send reply.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div>
      <button
        onClick={() => router.back()}
        className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" />
        Back
      </button>

      {error ? (
        <ErrorState message="Could not load this thread." />
      ) : isLoading ? (
        <Loading />
      ) : !data ? null : (
        <>
          <h1 className="mb-1 text-2xl font-semibold tracking-tight">
            {data.subject || "(no subject)"}
          </h1>
          <p className="mb-6 text-sm text-muted-foreground">
            {data.messages.length} message{data.messages.length === 1 ? "" : "s"}
          </p>

          {data.messages.length === 0 ? (
            <Empty title="No messages yet" />
          ) : (
            <div className="space-y-4">
              {data.messages.map((m) => (
                <Card key={m.id}>
                  <CardContent className="p-5">
                    <div className="mb-3 flex items-center justify-between gap-4">
                      <div className="flex items-center gap-2">
                        <span
                          className={cn(
                            "rounded-full px-2 py-0.5 text-xs font-medium",
                            m.direction === "inbound"
                              ? "bg-emerald-500/15 text-emerald-400"
                              : "bg-primary/15 text-primary",
                          )}
                        >
                          {m.direction === "inbound" ? "Received" : "Sent"}
                        </span>
                        <span className="text-sm font-medium">{m.from_addr}</span>
                      </div>
                      <span className="shrink-0 text-xs text-muted-foreground">
                        {formatFull(m.created_at)}
                      </span>
                    </div>
                    <p className="mb-2 text-xs text-muted-foreground">
                      To: {m.to_addrs.join(", ") || "—"}
                    </p>
                    <div className="whitespace-pre-wrap break-words text-sm leading-relaxed">
                      {m.text_body || <span className="text-muted-foreground">(no text body)</span>}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          <Card className="mt-6">
            <CardContent className="p-5">
              <form onSubmit={sendReply} className="space-y-3">
                <Textarea
                  placeholder={
                    latestInbound
                      ? "Write a reply…"
                      : "Replies are available once this thread has an inbound message."
                  }
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  disabled={!latestInbound || sending}
                  rows={4}
                />
                {replyError ? <p className="text-sm text-red-400">{replyError}</p> : null}
                <div className="flex justify-end">
                  <Button type="submit" disabled={!latestInbound || !text.trim() || sending}>
                    {sending ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Send className="h-4 w-4" />
                    )}
                    Send reply
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
