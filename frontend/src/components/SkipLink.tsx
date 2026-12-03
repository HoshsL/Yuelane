export function SkipLink({ target = "main-content", label = "跳到主要内容" }: {
  target?: string;
  label?: string;
}) {
  return <a className="skip-link" href={`#${target}`} onClick={(event) => {
    const content = document.getElementById(target);
    if (!content) return;
    event.preventDefault();
    content.focus({ preventScroll: true });
    content.scrollIntoView({ block: "start" });
  }}>{label}</a>;
}
