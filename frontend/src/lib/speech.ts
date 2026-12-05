/** Browser-provided English voices, with offline voices first. */
export function englishVoices(engine: SpeechSynthesis): SpeechSynthesisVoice[] {
  const english = engine.getVoices().filter((voice) => /^en(?:[-_]|$)/i.test(voice.lang));
  return [...english.filter((voice) => voice.localService), ...english.filter((voice) => !voice.localService)];
}
