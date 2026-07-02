"use client";

import * as React from "react";
import Link from "next/link";
import useSWR from "swr";
import { Loader2, Plus } from "lucide-react";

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
import type { Inbox, ListResponse } from "@/lib/types";
import { formatTime } from "@/lib/utils";

export default function InboxesPage() {
  const { data, error, isLoading, mutate } = useSWR<ListResponse<Inbox>>("inboxes", fetcher);

  const [open, setOpen] = React.useState(false);
  const [username, setUsername] = React.useState("");
  const [displayName, setDisplayName] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [formError, setFormError] = React.useState<string | null>(null);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setFormError(null);
    try {
      await apiPost("inboxes", {
        username: username.trim() || undefined,
        display_name: displayName.trim() || undefined,
      });
      setOpen(false);
      setUsername("");
      setDisplayName("");
      mutate();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Failed to create inbox.");
    } finally {
      setSubmitting(false);
    }
  }

  const inboxes = data?.data ?? [];

  return (
    <div>
      <PageHeader
        title="Inboxes"
        description="Real email addresses your agents own and can send/receive from."
        action={
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button>
                <Plus className="h-4 w-4" />
                Create inbox
              </Button>
            </DialogTrigger>
            <DialogContent>
              <form onSubmit={create}>
                <DialogHeader>
                  <DialogTitle>Create inbox</DialogTitle>
                  <DialogDescription>
                    Leave the username blank to auto-generate one.
                  </DialogDescription>
                </DialogHeader>
                <div className="my-4 space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="username">Username</Label>
                    <Input
                      id="username"
                      placeholder="ava"
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="display_name">Display name</Label>
                    <Input
                      id="display_name"
                      placeholder="Ava"
                      value={displayName}
                      onChange={(e) => setDisplayName(e.target.value)}
                    />
                  </div>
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

      <Card>
        <CardContent className="p-0">
          {error ? (
            <div className="p-5">
              <ErrorState message="Could not load inboxes." />
            </div>
          ) : isLoading ? (
            <Loading />
          ) : inboxes.length === 0 ? (
            <Empty title="No inboxes yet" hint="Create your first inbox to start sending and receiving." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Address</TableHead>
                  <TableHead>Display name</TableHead>
                  <TableHead>Created</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {inboxes.map((inbox) => (
                  <TableRow key={inbox.id}>
                    <TableCell>
                      <Link href={`/inboxes/${inbox.id}`} className="font-medium text-primary hover:underline">
                        {inbox.address}
                      </Link>
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {inbox.display_name || "—"}
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {formatTime(inbox.created_at)}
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
