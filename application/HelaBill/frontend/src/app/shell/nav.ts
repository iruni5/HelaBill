import {
  BarChart3,
  BookOpen,
  Calculator,
  CircleEllipsis,
  Home,
  Info,
  MessageCircle,
  ReceiptText,
  Settings,
  Upload,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export interface NavItem {
  to: string;
  labelKey: string;
  icon: LucideIcon;
  accent?: boolean;
}

/** Phone bottom bar: Home · Bills · Upload (accent, centre) · Assistant · More (§8). */
export const BOTTOM_NAV: NavItem[] = [
  { to: "/dashboard", labelKey: "nav.home", icon: Home },
  { to: "/bills", labelKey: "nav.bills", icon: ReceiptText },
  { to: "/upload", labelKey: "nav.upload", icon: Upload, accent: true },
  { to: "/assistant", labelKey: "nav.assistant", icon: MessageCircle },
  { to: "/more", labelKey: "nav.more", icon: CircleEllipsis },
];

/** Tablet rail and desktop sidebar. */
export const SIDE_NAV: NavItem[] = [
  { to: "/dashboard", labelKey: "nav.home", icon: Home },
  { to: "/bills", labelKey: "nav.bills", icon: ReceiptText },
  { to: "/upload", labelKey: "nav.upload", icon: Upload, accent: true },
  { to: "/analytics", labelKey: "nav.analytics", icon: BarChart3 },
  { to: "/assistant", labelKey: "nav.assistant", icon: MessageCircle },
  { to: "/calculator", labelKey: "nav.calculator", icon: Calculator },
  { to: "/knowledge", labelKey: "nav.knowledge", icon: BookOpen },
  { to: "/settings", labelKey: "nav.settings", icon: Settings },
  { to: "/about", labelKey: "nav.about", icon: Info },
];

/** Items reachable from the phone "More" page. */
export const MORE_NAV: NavItem[] = SIDE_NAV.filter((item) =>
  ["/analytics", "/calculator", "/knowledge", "/settings", "/about"].includes(item.to),
);

/** Which bottom-bar tab is active for a path ("/bills/123" → "/bills"). */
export function activeTab(pathname: string): string | null {
  if (pathname.startsWith("/documents")) return "/upload";
  const more = ["/analytics", "/calculator", "/knowledge", "/settings", "/about", "/more"];
  if (more.some((p) => pathname.startsWith(p))) return "/more";
  const match = BOTTOM_NAV.find(
    (item) => pathname === item.to || pathname.startsWith(`${item.to}/`),
  );
  return match ? match.to : null;
}
