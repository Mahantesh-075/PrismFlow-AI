import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import { clsx } from "clsx";
import type { ComponentProps } from "react";
const styles = cva(
  "inline-flex items-center justify-center gap-2 rounded-lg font-medium disabled:cursor-not-allowed disabled:opacity-40 transition",
  { variants: { variant: { default: "primary", outline: "outlineBtn" } } },
);
export function Button({
  variant = "outline",
  asChild = false,
  className,
  ...props
}: ComponentProps<"button"> & {
  variant?: "default" | "outline";
  asChild?: boolean;
}) {
  const Tag = asChild ? Slot : "button";
  return (
    <Tag className={twMerge(clsx(styles({ variant }), className))} {...props} />
  );
}
