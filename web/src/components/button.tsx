import type { ComponentProps } from "react";

const looks = {
  primary:
    "bg-pen text-on-pen hover:bg-pen-strong active:translate-y-px disabled:bg-raised disabled:text-ink-soft",
  plain:
    "bg-paper text-ink ring-1 ring-inset ring-rule-strong/60 hover:ring-pen hover:text-pen active:translate-y-px disabled:text-ink-soft disabled:ring-rule",
  quiet:
    "text-pen hover:bg-pen-wash active:bg-pen-wash disabled:text-ink-soft disabled:bg-transparent",
};

const base =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-md px-4 text-sm font-semibold whitespace-nowrap transition-[color,background-color,box-shadow] duration-150 disabled:cursor-not-allowed";

export function buttonClass(look: keyof typeof looks, extra = ""): string {
  return `${base} ${looks[look]} ${extra}`;
}

export function Button({
  look = "plain",
  className = "",
  type = "button",
  ...props
}: ComponentProps<"button"> & { look?: keyof typeof looks }) {
  return <button type={type} className={buttonClass(look, className)} {...props} />;
}

/** A square button that holds only an icon. `label` is its accessible name. */
export function IconButton({
  label,
  className = "",
  ...props
}: Omit<ComponentProps<"button">, "aria-label"> & { label: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={`inline-grid size-10 place-items-center rounded-md text-ink-soft transition-colors hover:bg-pen-wash hover:text-pen disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-ink-soft ${className}`}
      {...props}
    />
  );
}
