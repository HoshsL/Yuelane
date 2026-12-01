import type { ButtonHTMLAttributes, ReactNode } from "react";

export function PrimaryButton({
  children,
  loading = false,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  loading?: boolean;
}) {
  return (
    <button
      className={`button button-primary ${className}`.trim()}
      aria-busy={loading}
      disabled={loading || props.disabled}
      {...props}
    >
      {loading ? <span className="button-spinner" aria-hidden="true" /> : null}
      {children}
    </button>
  );
}

export function SecondaryButton({
  children,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={`button button-secondary ${className}`.trim()}
      {...props}
    >
      {children}
    </button>
  );
}

export function GhostButton({
  children,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={`button button-ghost ${className}`.trim()}
      {...props}
    >
      {children}
    </button>
  );
}

export function GeneratedBadge({
  children = "生成内容",
}: {
  children?: ReactNode;
}) {
  return <span className="badge badge-generated">{children}</span>;
}

export function StatusMessage({
  tone = "neutral",
  children,
}: {
  tone?: "neutral" | "error" | "success";
  children: ReactNode;
}) {
  return (
    <p className={`status-message status-${tone}`} role="status">
      {children}
    </p>
  );
}

export function SectionHeading({
  eyebrow,
  title,
  description,
}: {
  eyebrow: string;
  title: string;
  description: string;
}) {
  return (
    <header className="section-heading">
      <p className="eyebrow">{eyebrow}</p>
      <h2>{title}</h2>
      <p>{description}</p>
    </header>
  );
}
