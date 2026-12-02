import { Check } from "lucide-react";
import { Icon } from "../../components/Controls";
import { DIFFICULTIES, TOPICS } from "../../lib/articles";
import type { Difficulty, Topic } from "../../lib/articles";
import type { FeedSetting } from "../../lib/users";

/**
 * The source picker is shared by first-run guidance and the profile page so
 * labels, ordering and selection behaviour stay identical in both places.
 */
export function FeedPicker({ feeds, selected, onToggle }: {
  feeds: FeedSetting[];
  selected: string[];
  onToggle: (url: string) => void;
}) {
  return <ul className="feed-list">
    {feeds.map((feed) => {
      const on = selected.includes(feed.url);
      return <li key={feed.url}>
        <button type="button" aria-pressed={on} onClick={() => onToggle(feed.url)}>
          <span className="feed-check" data-on={on || undefined} aria-hidden="true">
            <Icon icon={Check} size={14} />
          </span>
          <span className="feed-copy">
            <strong>{feed.source}</strong>
            <small>{TOPICS[(feed.topic ?? "uncategorized") as Topic] ?? "未分类"} · {feed.difficulty ? DIFFICULTIES[feed.difficulty as Difficulty] ?? "不限难度" : "不限难度"}</small>
          </span>
        </button>
      </li>;
    })}
  </ul>;
}
