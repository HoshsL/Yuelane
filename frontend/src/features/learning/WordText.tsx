import { useToast } from "../../components/Toast";
import { Volume2 } from "lucide-react";
import { IconButton } from "../../components/Controls";
import { englishVoices } from "../../lib/speech";

type WordLike = { term: string; context?: string | null };

export function WordContext({ word, masked }: { word: WordLike; masked?: boolean }) {
  if (!word.context) return null;
  const start = word.context.toLowerCase().indexOf(word.term.toLowerCase());
  if (start < 0) return masked ? null : <span lang="en">{word.context}</span>;
  const end = start + word.term.length;
  return <span lang="en">{word.context.slice(0, start)}{masked ? <span aria-label="待回忆单词">____</span>
    : <mark>{word.context.slice(start, end)}</mark>}{word.context.slice(end)}</span>;
}

export function Pronounce({ term }: { term: string }) {
  const notify = useToast();
  return <span className="word-audio">
    <IconButton icon={Volume2} iconSize={16} label={"朗读 " + term} onClick={() => {
      const engine = window.speechSynthesis;
      const voice = engine && englishVoices(engine)[0];
      if (!voice || !("SpeechSynthesisUtterance" in window)) {
        notify("浏览器没有可用的英语语音，请添加英语语音包后重试。", "info"); return;
      }
      const utterance = new SpeechSynthesisUtterance(term);
      utterance.voice = voice;
      engine.cancel();
      engine.speak(utterance);
    }} />

  </span>;
}
