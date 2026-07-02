"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { ArrowLeft } from "lucide-react";

import { PageHeader } from "@/components/page-header";
import { Empty, ErrorState, Loading } from "@/components/states";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useLiveEvents } from "@/components/use-live-events";
import { fetcher } from "@/lib/fetcher";
import type { Inbox, ListResponse, ThreadSummary } from "@/lib/types";
import { formatTime } from "@/lib/utils";

export default function InboxDetailPage() {
  const { id } = useParams<{ id: string }>();
  const inbox = useSWR<Inbox>(`inboxes/${id}`, fetcher);
  const threads = useSWR<ListResponse<ThreadSummary>>(`inboxes/${id}/threads`, fetcher);

  useLiveEvents(
    React.useCallback(
      (event) => {
        if (event.inbox_id === id) threads.mutate();
      },
      [id, threads],
    ),
  );

  const rows = threads.data?.data ?? [];

  return (
    <div>
      <Link
        href="/inboxes"
        className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-4 w-4" />
        Inboxes
      </Link>
      <PageHeader
        title={inbox.data?.address || "Inbox"}
        description={inbox.data?.display_name || "Threads in this inbox."}
      />

      <Card>
        <CardContent className="p-0">
          {threads.error ? (
            <div className="p-5">
              <ErrorState message="Could not load threads." />
            </div>
          ) : threads.isLoading ? (
            <Loading />
          ) : rows.length === 0 ? (
            <Empty title="No messages yet" hint="Threads will appear here as mail arrives." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Subject</TableHead>
                  <TableHead className="w-24 text-right">Messages</TableHead>
                  <TableHead className="w-32 text-right">Last activity</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((t) => (
                  <TableRow key={t.id}>
                    <TableCell>
                      <Link href={`/threads/${t.id}`} className="font-medium text-primary hover:underline">
                        {t.subject || "(no subject)"}
                      </Link>
                    </TableCell>
                    <TableCell className="text-right tabular-nums text-muted-foreground">
                      {t.message_count}
                    </TableCell>
                    <TableCell className="text-right text-muted-foreground">
                      {formatTime(t.last_message_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
