import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium border",
  {
    variants: {
      variant: {
        default: "bg-violet-500/15 text-violet-300 border-violet-500/30 dark:text-violet-300 text-violet-700",
        blue: "bg-sky-500/15 text-sky-600 dark:text-sky-300 border-sky-500/30",
        success: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 border-emerald-500/30",
        warning: "bg-amber-500/15 text-amber-600 dark:text-amber-300 border-amber-500/30",
        danger: "bg-rose-500/15 text-rose-600 dark:text-rose-300 border-rose-500/30",
        muted: "bg-slate-500/10 text-[var(--text-secondary)] border-[var(--border-subtle)]",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant, className }))} {...props} />;
}
