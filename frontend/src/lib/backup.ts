import { apiGet, apiPost } from "./api";

export type BackupDocument = {
  format: "yuelane-backup";
  version: 1;
  exported_at: string;
  profile: { name: string; settings: Record<string, unknown>; onboarded_at: string | null };
  senses: unknown[];
  articles: unknown[];
  article_refs: unknown[];
  rows: Record<string, unknown[]>;
};

export type BackupSummary = {
  restored: boolean;
  profile: string;
  counts: Record<string, number>;
};

export const exportBackup = () => apiGet<BackupDocument>("/backup/export");

export const restoreBackup = (document: BackupDocument) =>
  apiPost<BackupSummary>("/backup/restore", document);

export function isBackupDocument(value: unknown): value is BackupDocument {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Partial<BackupDocument>;
  return candidate.format === "yuelane-backup"
    && candidate.version === 1
    && typeof candidate.profile === "object" && candidate.profile !== null
    && typeof candidate.rows === "object" && candidate.rows !== null;
}

export function backupFilename(day = new Date()) {
  return `yuelane-backup-${day.toISOString().slice(0, 10)}.json`;
}
