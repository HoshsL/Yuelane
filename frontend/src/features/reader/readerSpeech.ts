import { useEffect, useMemo, useRef, useState } from "react";
import type { Article } from "../../lib/articles";
import type { VoiceRate } from "./ReaderSettings";

type Sentence = { paragraph: number; sentence: number; text: string };
const sentenceSegmenter = typeof Intl.Segmenter === "function"
  ? new Intl.Segmenter("en", { granularity: "sentence" })
  : undefined;

export function useReaderSpeech(paragraphs: Article["paragraphs"], rate: VoiceRate) {
  const text = useMemo(() => paragraphs.map(({ text }) =>
    sentenceSegmenter ? Array.from(sentenceSegmenter.segment(text), ({ segment }) => segment) : [text],
  ), [paragraphs]);
  const sequence = useMemo(() => text.flatMap((sentences, paragraph) =>
    sentences.map((text, sentence) => ({ paragraph, sentence, text })),
  ), [text]);
  const [current, setCurrent] = useState<Sentence>();
  const [paused, setPaused] = useState(false);
  const [error, setError] = useState("");
  const playbackId = useRef(0);
  const voiceRate = useRef(rate);
  const utterance = useRef<SpeechSynthesisUtterance | null>(null);
  const latestText = useRef("");
  const supported = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;

  useEffect(() => { voiceRate.current = rate; }, [rate]);
  useEffect(() => {
    if (!supported) return;
    const engine = window.speechSynthesis;
    engine.getVoices();
    return () => {
      playbackId.current++;
      if (utterance.current) engine.cancel();
    };
  }, [supported]);

  function play(paragraphIndex: number) {
    if (!supported) return;
    const engine = window.speechSynthesis;
    const voices = engine.getVoices().filter((voice) => voice.localService && /^en(?:[-_]|$)/i.test(voice.lang));
    const voice = voices.find((item) => item.default) ?? voices[0];
    if (!voice) {
      setError("设备上没有可用的英语朗读语音。");
      return;
    }
    const id = ++playbackId.current;
    engine.cancel();
    setPaused(false);
    setError("");
    const first = sequence.findIndex((entry) => entry.paragraph === paragraphIndex);

    function speak(index: number) {
      if (id !== playbackId.current) return;
      const sentence = sequence[index];
      if (!sentence) {
        utterance.current = null;
        setCurrent(undefined);
        return;
      }
      const next = new SpeechSynthesisUtterance(sentence.text.trim());
      next.voice = voice;
      next.lang = voice.lang;
      next.rate = voiceRate.current;
      next.onend = () => speak(index + 1);
      next.onerror = () => {
        if (id !== playbackId.current) return;
        utterance.current = null;
        setCurrent(undefined);
        setError("朗读中断，请再次点击朗读。");
      };
      utterance.current = next;
      latestText.current = sentence.text;
      setCurrent(sentence);
      engine.speak(next);
    }

    speak(Math.max(0, first));
  }

  function stop() {
    playbackId.current++;
    utterance.current = null;
    window.speechSynthesis.cancel();
    setCurrent(undefined);
    setPaused(false);
  }

  function togglePause() {
    if (paused) window.speechSynthesis.resume();
    else window.speechSynthesis.pause();
    setPaused(!paused);
  }

  return { text, current, latestText: latestText.current, paused, error, supported, play, stop, togglePause, clearError: () => setError("") };
}
