/** True for http(s) links. HelaBill explainers use `about:` placeholders and are not linked. */
export function isWebUrl(url: string | null | undefined): url is string {
  return typeof url === "string" && /^https?:\/\//i.test(url);
}
