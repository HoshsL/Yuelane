import { DIFFICULTIES, TOPICS } from "../../lib/articles";
import type { Difficulty, Topic } from "../../lib/articles";
import type { FeedSetting } from "../../lib/users";

function describeFeed(feed: FeedSetting) {
  const topic = TOPICS[(feed.topic ?? "uncategorized") as Topic] ?? "未分类";
  const difficulty = DIFFICULTIES[feed.difficulty as Difficulty] ?? "不限难度";
  return topic + " · " + difficulty;
}

export function FeedPicker({ feeds, selected, onToggle, describe = describeFeed }: {
  feeds: FeedSetting[];
  selected: string[];
  onToggle: (url: string) => void;
  describe?: (feed: FeedSetting) => string;
}) {
  return <ul className="feed-list">
    {feeds.map((feed) => (
      <li key={feed.url}>
        <label className="feed-option">
          <input type="checkbox" checked={selected.includes(feed.url)} onChange={() => onToggle(feed.url)} />
          <span className="feed-copy">
            <strong>{feed.source}</strong>
            <small>{describe(feed)}</small>
          </span>
        </label>
      </li>
    ))}
  </ul>;
}
