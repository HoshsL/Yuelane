import type { LearningData, Word } from "../src/features/learning/learning";
import { localDate } from "../src/features/learning/learning";

const entries = [
  ["linger", "/ˈlɪŋɡə(r)/", "v.", "逗留；迟迟不散", "The last gulls linger where the tide has left a mirror.", 1, 2],
  ["shelter", "/ˈʃeltə(r)/", "n.", "庇护处；遮蔽", "An empty chair can be a kind of shelter.", 2, 1],
  ["canopy", "/ˈkænəpi/", "n.", "树冠；遮篷", "The canopy makes a small pocket of cooler air.", 3, 3],
  ["margin", "/ˈmɑːdʒɪn/", "n.", "边缘；余地", "A pale margin of salt marks the edge of the inlet.", 1, 4],
  ["convey", "/kənˈveɪ/", "v.", "传递；表达", "An honest error message should convey what happened.", 4, 3],
  ["unhurried", "/ʌnˈhʌrid/", "adj.", "从容的；不慌忙的", "The afternoon felt unexpectedly unhurried.", 2, 5],
  ["resilient", "/rɪˈzɪliənt/", "adj.", "有韧性的；能复原的", "A resilient street begins with good soil.", 3, 4],
  ["ebb", "/eb/", "v.", "退潮；逐渐减弱", "The water begins to ebb as the light changes.", 1, 5],
] as const;

function daysAgo(offset: number) {
  const date = new Date();
  date.setDate(date.getDate() - offset);
  return localDate(date);
}

export function mockLearning(): LearningData {
  const titles = ["What the Tide Leaves Behind", "A Room for Other Lives", "The Slow Work of Street Trees", "An Honest Error Message"];
  const words: Word[] = entries.map(([term, pronunciation, part, definition, context, articleId, level], index) => ({
    id: index + 1, term, pronunciation, part, definition, context, articleId, level,
    source: titles[articleId - 1], due: index < 4, added: daysAgo(index * 2),
  }));
  const days = Array.from({ length: 182 }, (_, index) => {
    const activity = index % 7 === 3 || index % 13 === 5 ? 0 : (index * 9 + Math.floor(index / 7) * 11 + 3) % 50 + 4;
    const reviewed = activity ? (index * 7 + 4) % 21 : 0;
    return { date: daysAgo(181 - index), minutes: activity, reviewed, scheduled: activity ? reviewed + index % 4 : 0,
      words: activity ? (index + 2) % 8 : 0, articleIds: activity ? [index % 4 + 1] : [] };
  });
  return {
    words, days, reviewIntervals: ["不到 1 天", "3 天", "8 天", "21 天"],
    reviewForecast: [0, 6, 9, 3, 0, 5, 2, 4, 3, 7, 2, 1, 4, 2, 3, 5, 1, 4, 2, 3, 1, 4, 2, 3, 1, 5, 2, 1, 3, 2],
    articles: titles.map((title, index) => ({
      id: index + 1, title, source: "阅澜测试读本", progress: [100, 42, 100, 68][index], date: daysAgo(index),
      cover: index === 0 ? new URL("./covers/low-tide-small.webp", import.meta.url).href
        : index === 1 ? new URL("./covers/reading-room-small.webp", import.meta.url).href : undefined,
    })),
    skills: [
      { label: "词汇广度", score: 72 }, { label: "语境推断", score: 65 }, { label: "长句理解", score: 58 },
      { label: "主旨提炼", score: 82 }, { label: "信息定位", score: 76 }, { label: "细节理解", score: 69 },
    ],
  };
}
