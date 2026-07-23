import { Info } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

export function StatCard({
  label,
  value,
  icon,
  accent,
  comingSoon,
}: {
  label: string;
  value: number | string;
  icon?: React.ReactNode;
  accent?: string;
  comingSoon?: boolean;
}) {
  return (
    <Card className={cn(comingSoon && "opacity-70")}>
      <CardContent className="flex items-start justify-between p-5">
        <div>
          <div className="flex items-center gap-1.5">
            <p className="text-sm text-muted-foreground">{label}</p>
            {comingSoon ? (
              <Tooltip>
                <TooltipTrigger asChild>
                  <button type="button" className="text-muted-foreground/70">
                    <Info className="h-3.5 w-3.5" />
                  </button>
                </TooltipTrigger>
                <TooltipContent>Bounce &amp; complaint tracking is coming soon.</TooltipContent>
              </Tooltip>
            ) : null}
          </div>
          <p className={cn("mt-2 text-3xl font-semibold tabular-nums", accent)}>{value}</p>
        </div>
        {icon ? (
          <div className="flex size-9 items-center justify-center rounded-lg bg-muted/50 text-muted-foreground">
            {icon}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
