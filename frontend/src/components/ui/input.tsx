import * as React from "react";
import { cn } from "@/lib/utils";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(({ className, ...p }, ref) => (
  <input ref={ref} className={cn("h-8 w-full rounded-md border border-border-strong bg-bg px-2.5 text-xs text-fg placeholder:text-muted/70 focus:border-accent focus:outline-none", className)} {...p} />
));
Input.displayName = "Input";

export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(({ className, ...p }, ref) => (
  <textarea ref={ref} className={cn("w-full rounded-md border border-border-strong bg-bg px-2.5 py-2 text-xs text-fg placeholder:text-muted/70 focus:border-accent focus:outline-none", className)} {...p} />
));
Textarea.displayName = "Textarea";

export function Select({ className, ...p }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn("h-8 rounded-md border border-border-strong bg-bg px-2 text-xs text-fg focus:border-accent focus:outline-none", className)} {...p} />;
}

export function Label({ children, className }: { children: React.ReactNode; className?: string }) {
  return <label className={cn("mb-1 block text-[10px] font-medium uppercase tracking-wider text-muted", className)}>{children}</label>;
}
