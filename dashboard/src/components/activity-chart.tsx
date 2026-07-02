"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { ActivityBucket } from "@/lib/types";

export function ActivityChart({ data, window }: { data: ActivityBucket[]; window: string }) {
  const chartData = data.map((b) => ({
    ...b,
    label: formatBucketLabel(b.bucket, window),
  }));

  return (
    <ResponsiveContainer width="100%" height={240}>
      <AreaChart data={chartData} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
        <defs>
          <linearGradient id="sentFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="hsl(245 75% 62%)" stopOpacity={0.5} />
            <stop offset="100%" stopColor="hsl(245 75% 62%)" stopOpacity={0} />
          </linearGradient>
          <linearGradient id="recvFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="hsl(160 70% 45%)" stopOpacity={0.5} />
            <stop offset="100%" stopColor="hsl(160 70% 45%)" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="hsl(222 14% 18%)" vertical={false} />
        <XAxis
          dataKey="label"
          tick={{ fill: "hsl(215 15% 58%)", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          minTickGap={32}
        />
        <YAxis
          allowDecimals={false}
          tick={{ fill: "hsl(215 15% 58%)", fontSize: 11 }}
          tickLine={false}
          axisLine={false}
          width={40}
        />
        <Tooltip
          contentStyle={{
            background: "hsl(222 18% 10%)",
            border: "1px solid hsl(222 14% 18%)",
            borderRadius: 8,
            fontSize: 12,
          }}
          labelStyle={{ color: "hsl(210 20% 92%)" }}
        />
        <Area
          type="monotone"
          dataKey="received"
          stroke="hsl(160 70% 45%)"
          fill="url(#recvFill)"
          strokeWidth={2}
          name="Received"
        />
        <Area
          type="monotone"
          dataKey="sent"
          stroke="hsl(245 75% 62%)"
          fill="url(#sentFill)"
          strokeWidth={2}
          name="Sent"
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

function formatBucketLabel(iso: string, window: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  if (window === "7d") {
    return date.toLocaleDateString(undefined, { weekday: "short", hour: "numeric" });
  }
  return date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}
