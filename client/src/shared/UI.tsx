import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { Sprout } from "lucide-react";
import { initials, type Person } from "./model";

const variants = cva("button", {
  variants: {
    variant: { primary: "primary", outline: "outline", ghost: "ghost" },
  },
  defaultVariants: { variant: "primary" },
});
export function Button({
  variant,
  asChild,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "outline" | "ghost";
  asChild?: boolean;
}) {
  const Component = asChild ? Slot : "button";
  return <Component className={variants({ variant, className })} {...props} />;
}
export function Avatar({
  person,
  small = false,
}: {
  person?: Person;
  small?: boolean;
}) {
  return (
    <span
      className={`avatar ${person?.color || "neutral"} ${small ? "small" : ""}`}
      title={person?.name || "Без исполнителя"}
    >
      {person ? initials(person.name) : "—"}
    </span>
  );
}
export function Brand() {
  return (
    <div className="brand">
      <Sprout size={25} strokeWidth={1.7} />
      Plan<span>T</span>
    </div>
  );
}
export function ErrorLine({ error }: { error: Error | null }) {
  return error ? (
    <p role="alert" className="error">
      {error.message}
    </p>
  ) : null;
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>;
}
