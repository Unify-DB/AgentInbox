"use client";

import * as React from "react";
import useSWR from "swr";
import { Loader2, Plus } from "lucide-react";

import { CopyButton } from "@/components/copy-button";
import { PageHeader } from "@/components/page-header";
import { Empty, ErrorState, Loading } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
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
import { apiPost, fetcher } from "@/lib/fetcher";
import type { ApiKey, ListResponse } from "@/lib/types";
import { formatTime } from "@/lib/utils";

export default function ApiKeysPage() {
  const { data, error, isLoading, mutate } = useSWR<ListResponse<ApiKey>>("api-keys", fetcher);

  const [open, setOpen] = React.useState(false);
  const [name, setName] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);
  const [created, setCreated] = React.useState<string | null>(null);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      const res = await apiPost<{ api_key: string }>("api-keys", { name: name.trim() || undefined });
      setCreated(res.api_key);
      setName("");
      setOpen(false);
      mutate();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create key.");
    } finally {
      setSubmitting(false);
    }
  }

  const keys = data?.data ?? [];

  return (
    <div>
      <PageHeader
        title="API Keys"
        description="Bearer keys scoped to this organization. Hashed at rest — shown once."
        action={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" />
                Create key
              </Button>
            </DialogTrigger>
            <DialogContent>
              <form onSubmit={create}>
                <DialogHeader>
                  <DialogTitle>Create API key</DialogTitle>
                  <DialogDescription>Give it a name so you can identify it later.</DialogDescription>
                </DialogHeader>
                <div className="my-4 space-y-2">
                  <Label htmlFor="name">Name</Label>
                  <Input
                    id="name"
                    placeholder="production"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                  {formError ? <p className="text-sm text-red-400">{formError}</p> : null}
                </div>
                <DialogFooter>
                  <Button type="submit" disabled={submitting}>
                    {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                    Create
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        }
      />

      {/* Show the plaintext key exactly once. */}
      <Dialog open={created !== null} onOpenChange={(o) => !o && setCreated(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Your new API key</DialogTitle>
            <DialogDescription>
              Copy it now — this is the only time it will be shown.
            </DialogDescription>
          </DialogHeader>
          <div className="flex items-center gap-2">
            <code className="flex-1 overflow-x-auto rounded-md border border-border bg-background px-3 py-2 font-mono text-sm">
              {created}
            </code>
            {created ? <CopyButton value={created} /> : null}
          </div>
        </DialogContent>
      </Dialog>

      <Card>
        <CardContent className="p-0">
          {error ? (
            <div className="p-5">
              <ErrorState message="Could not load API keys." />
            </div>
          ) : isLoading ? (
            <Loading />
          ) : keys.length === 0 ? (
            <Empty title="No API keys" hint="Create one to authenticate API requests." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Prefix</TableHead>
                  <TableHead>Name</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead>Last used</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {keys.map((k) => (
                  <TableRow key={k.id}>
                    <TableCell className="font-mono text-xs">{k.prefix}…</TableCell>
                    <TableCell className="text-muted-foreground">{k.name || "—"}</TableCell>
                    <TableCell className="text-muted-foreground">{formatTime(k.created_at)}</TableCell>
                    <TableCell className="text-muted-foreground">
                      {k.last_used_at ? formatTime(k.last_used_at) : "never"}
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
