import { useEffect, useState } from "react";
import type { ChangeEvent } from "react";
import { Button, Input, Modal } from "../../components/Controls";
import { useToast } from "../../components/Toast";
import { ApiError } from "../../lib/api";
import {
  backupFilename, exportBackup, isBackupDocument, restoreBackup,
} from "../../lib/backup";
import type { BackupDocument } from "../../lib/backup";

const RESTORED_FLAG = "yuelane:backup-restored";
const reason = (error: unknown) => error instanceof ApiError ? error.message : "操作未完成，请再试一次。";

export function BackupPanel() {
  const notify = useToast();
  const [exporting, setExporting] = useState(false);
  const [filename, setFilename] = useState("");
  const [selected, setSelected] = useState<BackupDocument | null>(null);
  const [pending, setPending] = useState<BackupDocument | null>(null);
  const [restoring, setRestoring] = useState(false);

  useEffect(() => {
    if (!sessionStorage.getItem(RESTORED_FLAG)) return;
    sessionStorage.removeItem(RESTORED_FLAG);
    notify("备份已恢复。", "success");
  }, [notify]);

  async function download() {
    if (exporting) return;
    setExporting(true);
    try {
      const payload = await exportBackup();
      const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      }));
      const link = document.createElement("a");
      link.href = url;
      link.download = backupFilename();
      document.body.append(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      notify("备份已下载，请妥善保存。", "success");
    } catch (error) {
      notify(reason(error), "error");
    } finally {
      setExporting(false);
    }
  }

  async function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelected(null);
    setFilename("");
    if (!file) return;
    try {
      const parsed: unknown = JSON.parse(await file.text());
      if (!isBackupDocument(parsed)) throw new Error("invalid backup");
      setFilename(file.name);
      setSelected(parsed);
    } catch {
      notify("这不是阅澜导出的备份文件。", "error");
      event.target.value = "";
    }
  }

  async function confirm() {
    if (!pending || restoring) return;
    setRestoring(true);
    try {
      await restoreBackup(pending);
      sessionStorage.setItem(RESTORED_FLAG, "1");
      window.location.reload();
    } catch (error) {
      notify(reason(error), "error");
      setRestoring(false);
    }
  }

  return <section className="user-panel backup-panel">
    <h2 className="section-title">数据备份</h2>
    <p className="muted">导出当前档案的生词、批注、收藏句、复习进度、阅读记录和设置。备份文件包含已保存的密钥，请妥善保管。</p>
    <p className="muted">恢复会替换当前档案的全部学习数据；建议先导出一份现有备份。</p>
    <div className="backup-actions">
      <Button variant="primary" busy={exporting} disabled={exporting} onClick={() => void download()}>
        导出备份
      </Button>
      <label className="field backup-file">选择备份文件
        <Input type="file" accept="application/json,.json" onChange={(event) => void choose(event)} />
      </label>
      <Button disabled={!selected || restoring} onClick={() => setPending(selected)}>
        恢复所选备份
      </Button>
    </div>
    {filename && <p className="muted">已选择：{filename}</p>}
    {pending && <Modal title="确认恢复备份" busy={restoring} onClose={() => setPending(null)}>
      <p>将用「{pending.profile.name}」的备份替换当前档案的学习数据。此操作不可撤销。</p>
      <p className="muted">备份时间：{pending.exported_at}</p>
      <div className="form-actions">
        <Button variant="danger" busy={restoring} disabled={restoring} data-initial-focus
          onClick={() => void confirm()}>确认恢复</Button>
        <Button variant="ghost" disabled={restoring} onClick={() => setPending(null)}>取消</Button>
      </div>
    </Modal>}
  </section>;
}
