import { useState } from "react";
import { Volume2 } from "lucide-react";
import { IconButton } from "../../components/Controls";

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
  const [message, setMessage] = useState("");
  return <span className="word-audio">
    <IconButton icon={Volume2} iconSize={16} label={"朗读 " + term} onClick={() => {
      const voice = window.speechSynthesis?.getVoices().find((item) => item.localService && /^en\b/i.test(item.lang));
      if (!voice) { setMessage("没有可用的本地英语语音。"); return; }
      const utterance = new SpeechSynthesisUtterance(term);
      utterance.voice = voice;
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utterance);
      setMessage("");
    }} />
    {message && <span role="status" className="word-audio-status">{message}</span>}
  </span>;
}
