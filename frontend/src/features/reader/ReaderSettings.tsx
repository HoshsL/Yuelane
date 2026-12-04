import type { CSSProperties } from "react";
import { Minus, Plus } from "lucide-react";
import { IconButton, SelectControl, SurfaceButton } from "../../components/Controls";

const key = "yuelane.reader.settings";
const fonts = ["serif", "sans"] as const;
const sizes = [17, 18, 19, 20, 22] as const;
const lines = [1.6, 1.75, 1.9] as const;
const measures = [640, 700, 760] as const;
const themes = { system: "跟随界面", paper: "纸", white: "白" } as const;
type ReadingTheme = keyof typeof themes;
export const rates = [0.8, 1, 1.2] as const;

export type VoiceRate = (typeof rates)[number];
export type Preferences = {
  font: (typeof fonts)[number];
  fontSize?: (typeof sizes)[number];
  lineHeight?: (typeof lines)[number];
  measure: (typeof measures)[number];
  theme: ReadingTheme;
  ttsRate: VoiceRate;
  voiceURI?: string;
};

function valid<T>(values: readonly T[], value: unknown) {
  return values.find((allowed) => allowed === value);
}

export function readPreferences(): Preferences {
  let stored: Partial<Preferences> = {};
  try {
    stored = JSON.parse(localStorage.getItem(key) ?? "{}") ?? {};
  } catch {
    // Reading remains available when browser storage is blocked.
  }
  return {
    font: valid(fonts, stored.font) ?? "serif",
    fontSize: valid(sizes, stored.fontSize),
    lineHeight: valid(lines, stored.lineHeight),
    measure: valid(measures, stored.measure) ?? 700,
    theme: stored.theme === "paper" || stored.theme === "white" ? stored.theme : "system",
    ttsRate: valid(rates, stored.ttsRate) ?? 1,
    voiceURI: typeof stored.voiceURI === "string" ? stored.voiceURI : undefined,
  };
}

export function savePreferences(preferences: Preferences) {
  try {
    localStorage.setItem(key, JSON.stringify(preferences));
  } catch {
    // Changes still apply until the page is closed.
  }
}

export function preferenceStyle(preferences: Preferences): CSSProperties {
  return {
    "--reader-user-font": preferences.font === "sans" ? "var(--yl-font-sans)" : "var(--yl-font-serif)",
    "--reader-user-size": preferences.fontSize ? preferences.fontSize + "px" : undefined,
    "--reader-user-line": preferences.lineHeight,
    "--reader-user-width": {
      640: "var(--yl-measure-reading-min)",
      700: "var(--yl-measure-reading)",
      760: "var(--yl-measure-reading-max)",
    }[preferences.measure],
  } as CSSProperties;
}

function Choices<T extends string | number>({ label, options, selected, onSelect }: {
  label: string;
  options: readonly { value: T; label: string }[];
  selected?: T;
  onSelect: (value: T) => void;
}) {
  return (
    <fieldset className="setting-group">
      <legend>{label}</legend>
      <div className="setting-choices">
        {options.map((option) => (
          <SurfaceButton type="button" key={option.value} aria-pressed={option.value === selected}
            onClick={() => onSelect(option.value)}>{option.label}</SurfaceButton>
        ))}
      </div>
    </fieldset>
  );
}

export function RateSelect({ rate, setRate }: { rate: VoiceRate; setRate: (rate: VoiceRate) => void }) {
  return (
    <SelectControl variant="toolbar" className="rate-input" aria-label="朗读语速" value={rate}
      onChange={(event) => setRate(Number(event.target.value) as VoiceRate)}>
      {rates.map((value) => <option key={value} value={value}>{value.toFixed(1)}×</option>)}
    </SelectControl>
  );
}

export type VoiceOption = { value: string; label: string };

export function VoiceSelect({ value, options, onChange }: {
  value?: string;
  options: readonly VoiceOption[];
  onChange: (value?: string) => void;
}) {
  // A stored voice can be gone after switching devices or removing a language
  // pack. Falling back to the empty value keeps the control readable instead of
  // showing a blank row with no matching option.
  const selected = options.some((option) => option.value === value) ? value : undefined;
  return (
    <select className="input rate-input" aria-label="朗读音色" value={selected ?? ""}
      onChange={(event) => onChange(event.target.value || undefined)}>
      <option value="">自动选择</option>
      {options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>
  );
}

export function ReaderSettings({ settings, mobile, onChange, voiceOptions = [] }: {
  settings: Preferences;
  mobile: boolean;
  onChange: (settings: Preferences) => void;
  voiceOptions?: readonly VoiceOption[];
}) {
  const currentSize = settings.fontSize ?? (mobile ? 17 : 19);
  const index = sizes.indexOf(currentSize);
  return (
    <div className="reading-settings">
      <Choices label="字体" options={[{ value: "serif", label: "衬线" }, { value: "sans", label: "无衬线" }]}
        selected={settings.font} onSelect={(font) => onChange({ ...settings, font })} />
      <fieldset className="setting-group">
        <legend>字号</legend>
        <div className="size-stepper">
          <IconButton icon={Minus} iconSize={16} label="减小字号" disabled={index === 0}
            onClick={() => onChange({ ...settings, fontSize: sizes[index - 1] })} />
          <output aria-live="polite"><span className="content-change" key={currentSize}>{currentSize}</span></output>
          <IconButton icon={Plus} iconSize={16} label="增大字号" disabled={index === sizes.length - 1}
            onClick={() => onChange({ ...settings, fontSize: sizes[index + 1] })} />
        </div>
      </fieldset>
      <Choices label="行距" options={lines.map((value, i) => ({ value, label: ["紧凑", "标准", "舒展"][i] }))}
        selected={settings.lineHeight ?? 1.75} onSelect={(lineHeight) => onChange({ ...settings, lineHeight })} />
      <Choices label="版心" options={measures.map((value) => ({ value, label: String(value) }))}
        selected={settings.measure} onSelect={(measure) => onChange({ ...settings, measure })} />
      <fieldset className="setting-group">
        <legend>主题</legend>
        <div className="reading-themes">
          {(Object.keys(themes) as ReadingTheme[]).map((theme) => (
            <SurfaceButton type="button" key={theme} aria-pressed={settings.theme === theme}
              onClick={() => onChange({ ...settings, theme })}>
              <span className="theme-swatch" data-reading-theme={theme} aria-hidden="true" />
              {themes[theme]}
            </SurfaceButton>
          ))}
        </div>
      </fieldset>
      <div className="setting-group">
        <p>朗读语速</p>
        <RateSelect rate={settings.ttsRate} setRate={(ttsRate) => onChange({ ...settings, ttsRate })} />
      </div>
      <div className="setting-group">
        <p>朗读音色</p>
        {voiceOptions.length > 0
          ? <VoiceSelect value={settings.voiceURI} options={voiceOptions}
              onChange={(voiceURI) => onChange({ ...settings, voiceURI })} />
          : <p className="muted">当前浏览器没有检测到英语语音，朗读暂不可用。</p>}
      </div>
    </div>
  );
}
