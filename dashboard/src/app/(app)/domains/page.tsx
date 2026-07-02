"use client";

import * as React from "react";
import { Loader2 } from "lucide-react";

import { CopyButton } from "@/components/copy-button";
import { PageHeader } from "@/components/page-header";
import { Empty, ErrorState, Loading } from "@/components/states";
import useSWR from "swr";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { fetcher } from "@/lib/fetcher";
import type { Domain, ListResponse } from "@/lib/types";
import { formatTime } from "@/lib/utils";

export default function DomainsPage() {
  const { data, error, isLoading } = useSWR<ListResponse<Domain>>("domains", fetcher);
  const [dnsFor, setDnsFor] = React.useState<Domain | null>(null);

  const domains = data?.data ?? [];

  return (
    <div>
      <PageHeader title="Domains" description="Sending domains and their DNS records." />

      <DnsDialog domain={dnsFor} onClose={() => setDnsFor(null)} />

      <Card>
        <CardContent className="p-0">
          {error ? (
            <div className="p-5">
              <ErrorState message="Could not load domains." />
            </div>
          ) : isLoading ? (
            <Loading />
          ) : domains.length === 0 ? (
            <Empty title="No domains yet" hint="A domain is provisioned when you create your first inbox." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Verified</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead className="text-right">DNS</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {domains.map((d) => (
                  <TableRow key={d.id}>
                    <TableCell className="font-medium">{d.name}</TableCell>
                    <TableCell>
                      <Badge variant={d.verified ? "success" : "warning"}>
                        {d.verified ? "verified" : "pending"}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-muted-foreground">{formatTime(d.created_at)}</TableCell>
                    <TableCell className="text-right">
                      <Button variant="outline" size="sm" onClick={() => setDnsFor(d)}>
                        View DNS records
                      </Button>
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

function DnsDialog({ domain, onClose }: { domain: Domain | null; onClose: () => void }) {
  const { data, error, isLoading } = useSWR<{ records: string }>(
    domain ? `domains/${domain.id}/dns` : null,
    fetcher,
  );

  return (
    <Dialog open={domain !== null} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>DNS records{domain ? ` — ${domain.name}` : ""}</DialogTitle>
          <DialogDescription>
            Publish these MX / SPF / DKIM / DMARC records with your DNS provider.
          </DialogDescription>
        </DialogHeader>
        {error ? (
          <ErrorState message="Could not load DNS records." />
        ) : isLoading ? (
          <div className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading…
          </div>
        ) : data ? (
          <div className="space-y-3">
            <pre className="max-h-[50vh] overflow-auto rounded-md border border-border bg-background p-4 font-mono text-xs leading-relaxed">
              {data.records}
            </pre>
            <div className="flex justify-end">
              <CopyButton value={data.records} label="Copy records" />
            </div>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}
