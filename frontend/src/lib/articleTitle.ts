export function titleLanguage(title: string) {
  return /^\s*\p{Script=Han}/u.test(title) ? "zh-CN" : "en";
}
