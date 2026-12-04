import { useEffect, useMemo, useRef, useState } from "react";
import type { Article } from "../../lib/articles";
import type { VoiceRate } from "./ReaderSettings";

type Sentence = { paragraph: number; sentence: number; text: string };

const sentenceSegmenter = typeof Intl.Segmenter === "function"
  ? new Intl.Segmenter("en", { granularity: "sentence" })
  : undefined;

const ENGLISH_VOICE = /^en(?:[-_]|$)/i;

/**
 * English voices, local ones first.
 *
 * Filtering on `localService` alone hides every reader whose system only ships
 * network voices (Edge and several Chrome builds), which looks exactly like
 * "speech is not implemented". Local voices stay first so reading still works
 * offline and does not wait on the network.
 */
function englishVoices(engine: SpeechSynthesis): SpeechSynthesisVoice[] {
  const english = engine.getVoices().filter((voice) => ENGLISH_VOICE.test(voice.lang));
  const local = english.filter((voice) => voice.localService);
  const remote = english.filter((voice) => !voice.localService);
  return [...local, ...remote];
}

export function useReaderSpeech(
  paragraphs: Article["paragraphs"],
  rate: VoiceRate,
  preferredVoiceURI?: string,
) {
  const text = useMemo(() => paragraphs.map(({ text }) =>
    sentenceSegmenter ? Array.from(sentenceSegmenter.segment(text), ({ segment }) => segment) : [text],
  ), [paragraphs]);
  const sequence = useMemo(() => text.flatMap((sentences, paragraph) =>
    sentences.map((text, sentence) => ({ paragraph, sentence, text })),
  ), [text]);
  const [current, setCurrent] = useState<Sentence>();
  const [paused, setPaused] = useState(false);
  const [error, setError] = useState("");
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [activeVoiceURI, setActiveVoiceURI] = useState<string>();
  const playbackId = useRef(0);
  const voiceRate = useRef(rate);
  const preferredVoice = useRef(preferredVoiceURI);
  const utterance = useRef<SpeechSynthesisUtterance | null>(null);
  const latestText = useRef("");
  const supported = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;

  useEffect(() => { voiceRate.current = rate; }, [rate]);
  useEffect(() => { preferredVoice.current = preferredVoiceURI; }, [preferredVoiceURI]);

  useEffect(() => {
    if (!supported) return;
    const engine = window.speechSynthesis;
    const sync = () => setVoices(englishVoices(engine));
    // Chrome fills the voice list asynchronously; without this listener the
    // first click can see an empty list and report "no voice available".
    sync();
    engine.addEventListener("voiceschanged", sync);
    return () => {
      engine.removeEventListener("voiceschanged", sync);
      playbackId.current++;
      engine.cancel();
    };
    // Deliberately not keyed on the preferred voice: switching the voice must
    // not cancel playback that is already running.
  }, [supported]);

  function pickVoice(): SpeechSynthesisVoice | undefined {
    const available = englishVoices(window.speechSynthesis);
    setVoices(available);
    const wanted = preferredVoice.current
      ? available.find((voice) => voice.voiceURI === preferredVoice.current)
      : undefined;
    if (wanted) return wanted;
    // Local voices are preferred even when the system marks a remote voice as
    // the default, so reading keeps working without a network connection.
    const local = available.filter((voice) => voice.localService);
    const pool = local.length > 0 ? local : available;
    return pool.find((voice) => voice.default) ?? pool[0];
  }

  function play(paragraphIndex: number) {
    if (!supported) return;
    const engine = window.speechSynthesis;
    const voice = pickVoice();
    if (!voice) {
      setError("浏览器没有可用的英语语音，请在系统中添加英语语音包后再试。");
      return;
    }
    const chosen: SpeechSynthesisVoice = voice;
    setActiveVoiceURI(chosen.voiceURI);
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
      next.voice = chosen;
      next.lang = chosen.lang;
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

  return {
    text,
    current,
    latestText: latestText.current,
    paused,
    error,
    supported,
    voices,
    activeVoiceURI,
    play,
    stop,
    togglePause,
    clearError: () => setError(""),
  };
}
