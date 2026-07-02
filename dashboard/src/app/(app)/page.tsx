"use client";

import * as React from "react";
import Link from "next/link";
import useSWR from "swr";
import { ArrowDownLeft, ArrowUpRight, Globe, Inbox, Radio, Webhook } from "lucide-react";

import { ActivityChart } from "@/components/activity-chart";
import { PageHeader } from "@/components/page-header";
import { StatCard } from "@/components/stat-card";
import { Empty, ErrorState, Loading } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useLiveEvents } from "@/components/use-live-events";
import { fetcher } from "@/lib/fetcher";
import type { ListResponse, OrgThread, StatsOverview } from "@/lib/types";
import { cn, formatTime } from "@/lib/utils";

type Window = "24h" | "7d";

export default function OverviewPage() {
  const [window, setWindow] = React.useState<Window>("24h");
  const [liveBump, setLiveBump] = React.useState({ sent: 0, received: 0 });

  const stats = useSWR<StatsOverview>(`stats/overview?window=${window}`, fetcher, {
    refreshInterval: 60_000,
  });
  const threads = useSWR<ListResponse<OrgThread>>("threads?limit=50", fetcher);

  // Reset optimistic bumps whenever fresh stats arrive.
  React.useEffect(() => {
    setLiveBump({ sent: 0, received: 0 });
  }, [stats.data]);

  const { connected } = useLiveEvents(
    React.useCallback(
      (event) => {
        if (event.type === "message.received") {
          setLiveBump((b) => ({ ...b, received: b.received + 1 }));
        } else if (event.type === "message.sent") {
          setLiveBump((b) => ({ ...b, sent: b.sent + 1 }));
        }
        // Pull authoritative numbers + newest threads.
        stats.mutate();
        threads.mutate();
      },
      [stats, threads],
    ),
  );

  const sent = (stats.data?.sent ?? 0) + liveBump.sent;
  const received = (stats.data?.received ?? 0) + liveBump.received;

  return (
    <div>
      <PageHeader
        title="Overview"
        description="Live activity across all of your organization's inboxes."
        action={
          <div className="flex items-center gap-3">
            <span
              className={cn(
                "flex items-center gap-1.5 text-xs",
                connected ? "text-emerald-400" : "text-muted-foreground",
              )}
              title={connected ? "Live updates connected" : "Reconnecting…"}
            >
              <Radio className="h-3.5 w-3.5" />
              {connected ? "Live" : "Offline"}
            </span>
            <div className="flex rounded-md border border-border p-0.5">
              {(["24h", "7d"] as Window[]).map((w) => (
                <button
                  key={w}
                  onClick={() => setWindow(w)}
                  className={cn(
                    "rounded px-3 py-1 text-xs font-medium transition-colors",
                    window === w
                      ? "bg-primary text-primary-foreground"
                      : "text-muted-foreground hover:text-foreground",
                  )}
                >
                  {w === "24h" ? "24 hours" : "7 days"}
                </button>
              ))}
            </div>
          </div>
        }
      />

      {stats.error ? <ErrorState message="Could not load stats." /> : null}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          label="Sent"
          value={sent}
          icon={<ArrowUpRight className="h-5 w-5" />}
          accent="text-primary"
        />
        <StatCard
          label="Received"
          value={received}
          icon={<ArrowDownLeft className="h-5 w-5" />}
          accent="text-emerald-400"
        />
        <StatCard label="Complained" value={0} comingSoon />
        <StatCard label="Bounced" value={0} comingSoon />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle>Activity</CardTitle>
            <div className="flex items-center gap-4 text-xs text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-primary" /> Sent
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-emerald-400" /> Received
              </span>
            </div>
          </CardHeader>
          <CardContent>
            {stats.isLoading ? (
              <Loading />
            ) : stats.data ? (
              <ActivityChart data={stats.data.activity} window={window} />
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Resources</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <ResourceRow
              href="/inboxes"
              icon={<Inbox className="h-4 w-4" />}
              label="Inboxes"
              value={stats.data?.resources.inboxes ?? 0}
            />
            <ResourceRow
              href="/domains"
              icon={<Globe className="h-4 w-4" />}
              label="Domains"
              value={stats.data?.resources.domains ?? 0}
            />
            <ResourceRow
              href="/webhooks"
              icon={<Webhook className="h-4 w-4" />}
              label="Webhooks"
              value={stats.data?.resources.webhooks ?? 0}
            />
          </CardContent>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader>
          <CardTitle>Unified inbox</CardTitle>
        </CardHeader>
        <CardContent>
          {threads.error ? (
            <ErrorState message="Could not load threads." />
          ) : threads.isLoading ? (
            <Loading />
          ) : (threads.data?.data.length ?? 0) === 0 ? (
            <Empty
              title="No messages yet"
              hint="Send an email to one of your inboxes and it will appear here in real time."
            />
          ) : (
            <ul className="divide-y divide-border">
              {threads.data!.data.map((t) => (
                <li key={t.id}>
                  <Link
                    href={`/threads/${t.id}`}
                    className="flex items-start gap-4 rounded-md px-2 py-3 transition-colors hover:bg-accent/40"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <p className="truncate text-sm font-medium">
                          {t.subject || "(no subject)"}
                        </p>
                        <span className="shrink-0 text-xs text-muted-foreground">
                          · {t.inbox_address}
                        </span>
                      </div>
                      <p className="mt-0.5 truncate text-sm text-muted-foreground">
                        {t.preview || "No preview available"}
                      </p>
                    </div>
                    <div className="shrink-0 text-right">
                      <p className="text-xs text-muted-foreground">{formatTime(t.last_message_at)}</p>
                      <p className="mt-1 text-xs text-muted-foreground">{t.message_count} msg</p>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function ResourceRow({
  href,
  icon,
  label,
  value,
}: {
  href: string;
  icon: React.ReactNode;
  label: string;
  value: number;
}) {
  return (
    <Link
      href={href}
      className="flex items-center justify-between rounded-md px-2 py-2 transition-colors hover:bg-accent/40"
    >
      <span className="flex items-center gap-2 text-sm text-muted-foreground">
        {icon}
        {label}
      </span>
      <span className="text-lg font-semibold tabular-nums">{value}</span>
    </Link>
  );
}
