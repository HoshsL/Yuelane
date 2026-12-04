import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button, Icon } from "./Controls";

/** Shared page navigation for ledgers that load one page at a time. */
export function Pagination({ page, pageCount, onChange, controls, disabled }: {
  page: number;
  pageCount: number;
  onChange: (page: number) => void;
  controls?: string;
  disabled?: boolean;
}) {
  if (pageCount <= 1) return null;
  return <div className="pagination" data-align="center">
    <Button variant="ghost" aria-controls={controls} disabled={page <= 1 || disabled}
      onClick={() => onChange(page - 1)}><Icon icon={ChevronLeft} />上一页</Button>
    <span className="pagination-status" aria-live="polite">第 {page} / {pageCount} 页</span>
    <Button variant="ghost" aria-controls={controls} disabled={page >= pageCount || disabled}
      onClick={() => onChange(page + 1)}>下一页<Icon icon={ChevronRight} /></Button>
  </div>;
}
