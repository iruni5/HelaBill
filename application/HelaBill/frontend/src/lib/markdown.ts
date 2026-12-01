import DOMPurify from "dompurify";
import { marked } from "marked";

/**
 * Render assistant markdown safely. This is the ONLY place the app uses
 * dangerouslySetInnerHTML (§9): the HTML is sanitised with DOMPurify and links open in a new tab.
 * Citation markers like [c3] become small superscript chips.
 */
export function renderMarkdown(source: string): string {
  const escaped = source.replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const withCitations = escaped.replace(/\[(c\d{1,3})\]/g, '<sup class="cite">$1</sup>');
  const html = marked.parse(withCitations, { async: false, gfm: true, breaks: true });
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a", "sup", "code", "blockquote"],
    ALLOWED_ATTR: ["href", "class", "target", "rel"],
  });
}

if (typeof window !== "undefined") {
  DOMPurify.addHook("afterSanitizeAttributes", (node) => {
    if (node.tagName === "A") {
      node.setAttribute("target", "_blank");
      node.setAttribute("rel", "noopener noreferrer");
    }
  });
}
