import logo from "../../../design-system/logo.svg";

export function Brand({ href, label }: { href?: string; label?: string }) {
  const wordmark = <><img width={36} height={36} src={logo} alt="" /><span>阅澜</span></>;
  return href
    ? <a className="brand" href={href} aria-label={label}>{wordmark}</a>
    : <div className="brand">{wordmark}</div>;
}
