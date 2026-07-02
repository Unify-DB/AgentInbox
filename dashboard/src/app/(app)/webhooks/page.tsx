"use client";

import * as React from "react";
import useSWR from "swr";
import { Loader2, Plus } from "lucide-react";

import { CopyButton } from "@/components/copy-button";
import { PageHeader } from "@/components/page-header";
import { Empty, ErrorState, Loading } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useLiveEvents } from "@/components/use-live-events";
import { apiPost, fetcher } from "@/lib/fetcher";
import type { ListResponse, WebhookDelivery, WebhookEndpoint } from "@/lib/types";
import { formatTime } from "@/lib/utils";

function statusVariant(status: string): "success" | "warning" | "destructive" | "secondary" {
  if (status === "success") return "success";
  if (status === "pending") return "warning";
  if (status === "failed") return "destructive";
  return "secondary";
}

export default function WebhooksPage() {
  const endpoints = useSWR<ListResponse<WebhookEndpoint>>("webhooks", fetcher);
  const deliveries = useSWR<ListResponse<WebhookDelivery>>("webhooks/deliveries?limit=50", fetcher, {
    refreshInterval: 15_000,
  });

  useLiveEvents(React.useCallback(() => deliveries.mutate(), [deliveries]));

  const [open, setOpen] = React.useState(false);
  const [url, setUrl] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);
  const [secret, setSecret] = React.useState<string | null>(null);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      const created = await apiPost<{ secret: string }>("webhooks", { url: url.trim() });
      setSecret(created.secret);
      setUrl("");
      setOpen(false);
      endpoints.mutate();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create webhook.");
    } finally {
      setSubmitting(false);
    }
  }

  const eps = endpoints.data?.data ?? [];
  const dels = deliveries.data?.data ?? [];

  return (
    <div>
      <PageHeader
        title="Webhooks"
        description="Signed, real-time event delivery to your endpoints."
        action={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" />
                Create webhook
              </Button>
            </DialogTrigger>
            <DialogContent>
              <form onSubmit={create}>
                <DialogHeader>
                  <DialogTitle>Create webhook</DialogTitle>
                  <DialogDescription>
                    We&apos;ll POST signed <code>message.received</code> events to this URL.
                  </DialogDescription>
                </DialogHeader>
                <div className="my-4 space-y-2">
                  <Label htmlFor="url">Endpoint URL</Label>
                  <Input
                    id="url"
                    placeholder="https://example.com/hook"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                  />
                  {formError ? <p className="text-sm text-red-400">{formError}</p> : null}
                </div>
                <DialogFooter>
                  <Button type="submit" disabled={submitting || !url.trim()}>
                    {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                    Create
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      {/* Reveal the signing secret exactly once. */}
      <Dialog open={secret !== null} onOpenChange={(o) => !o && setSecret(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Signing secret</DialogTitle>
            <DialogDescription>
              Copy this now — it is shown only once and used to verify the{" "}
              <code>X-Agentinbox-Signature</code> header.
            </DialogDescription>
          </DialogHeader>
          <div className="flex items-center gap-2">
            <code className="flex-1 overflow-x-auto rounded-md border border-border bg-background px-3 py-2 font-mono text-sm">
              {secret}
            </code>
            {secret ? <CopyButton value={secret} /> : null}
          </div>
        </DialogContent>
      </Dialog>

      <Card>
        <CardHeader>
          <CardTitle>Endpoints</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {endpoints.error ? (
            <div className="p-5">
              <ErrorState message="Could not load endpoints." />
            </div>
          ) : endpoints.isLoading ? (
            <Loading />
          ) : eps.length === 0 ? (
            <Empty title="No webhooks yet" hint="Create one to receive real-time events." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>URL</TableHead>
                  <TableHead>Events</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Created</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {eps.map((e) => (
                  <TableRow key={e.id}>
                    <TableCell className="font-mono text-xs">{e.url}</TableCell>
                    <TableCell className="text-muted-foreground">{e.events.join(", ")}</TableCell>
                    <TableCell>
                      <Badge variant={e.active ? "success" : "secondary"}>
                        {e.active ? "active" : "inactive"}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right text-muted-foreground">
                      {formatTime(e.created_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Card className="mt-6">
        <CardHeader>
          <CardTitle>Deliveries</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {deliveries.error ? (
            <div className="p-5">
              <ErrorState message="Could not load deliveries." />
            </div>
          ) : deliveries.isLoading ? (
            <Loading />
          ) : dels.length === 0 ? (
            <Empty title="No deliveries yet" hint="Delivery attempts appear here as events fire." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Event</TableHead>
                  <TableHead>URL</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Attempts</TableHead>
                  <TableHead>Last error</TableHead>
                  <TableHead className="text-right">Time</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {dels.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell className="font-mono text-xs">{d.event_type}</TableCell>
                    <TableCell className="max-w-[220px] truncate font-mono text-xs" title={d.url}>
                      {d.url}
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusVariant(d.status)}>{d.status}</Badge>
                    </TableCell>
                    <TableCell className="text-right tabular-nums text-muted-foreground">
                      {d.attempts}
                    </TableCell>
                    <TableCell className="max-w-[200px] truncate text-xs text-red-400" title={d.last_error ?? ""}>
                      {d.last_error || "—"}
                    </TableCell>
                    <TableCell className="text-right text-muted-foreground">
                      {formatTime(d.created_at)}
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
