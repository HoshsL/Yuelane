import type { ReactNode } from "react";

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
    <p className={`status-message status-${tone}`} role={tone === "error" ? "alert" : "status"}>
      {children}
    </p>
  );
}

export function SectionHeading({
  id,
  eyebrow,
  title,
  description,
}: {
  id: string;
  eyebrow: string;
  title: string;
  description: string;
}) {
  return (
    <header className="section-heading">
      <p className="eyebrow">{eyebrow}</p>
      <h2 id={id}>{title}</h2>
      <p>{description}</p>
    </header>
  );
}
