import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl text-sm font-semibold transition-all duration-200 active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-500/70 disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        default:
          "bg-tracex-gradient text-white shadow-[0_0_24px_-6px_rgba(168,85,247,0.65)] hover:brightness-110",
        secondary:
          "bg-[#17131F] text-white border border-purple-500/25 hover:border-purple-400/50 hover:bg-[#1F182B]",
        outline:
          "border border-white/15 bg-[#101014] text-zinc-100 hover:bg-[#17131F] hover:border-purple-400/40",
        ghost: "hover:bg-white/5 text-zinc-300 hover:text-white",
        destructive:
          "bg-rose-600/90 text-white hover:bg-rose-500 shadow-[0_0_18px_-6px_rgba(244,63,94,0.5)]",
      },
      size: {
        default: "h-9 px-4 py-2",
        sm: "h-8 rounded-lg px-3 text-xs",
        lg: "h-11 rounded-xl px-6 text-sm",
        icon: "h-9 w-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={cn(buttonVariants({ variant, size, className }))}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";
