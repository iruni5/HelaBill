import { Link } from "react-router";
import { useTranslation } from "react-i18next";
import { ChevronRight, LogOut } from "lucide-react";
import { Card } from "@/design-system/Card";
import { useAuth } from "@/features/auth/context";
import { MORE_NAV } from "@/app/shell/nav";

/** Phone "More" tab: the destinations that don't fit in the bottom bar. */
export default function MorePage() {
  const { t } = useTranslation();
  const { signOut } = useAuth();
  return (
    <>
      <h1 className="t-h1 mb-5">{t("more.title")}</h1>
      <Card padded={false}>
        <ul>
          {MORE_NAV.map(({ to, labelKey, icon: Icon }) => (
            <li key={to} className="border-b border-border last:border-0">
              <Link to={to} className="flex min-h-14 items-center gap-3 px-4">
                <Icon size={20} className="text-text-2" aria-hidden />
                <span className="flex-1 text-text-1">{t(labelKey)}</span>
                <ChevronRight size={18} className="text-text-3" aria-hidden />
              </Link>
            </li>
          ))}
          <li>
            <button
              type="button"
              onClick={() => void signOut()}
              className="flex min-h-14 w-full items-center gap-3 px-4 text-left"
            >
              <LogOut size={20} className="text-text-2" aria-hidden />
              <span className="flex-1 text-text-1">{t("nav.signOut")}</span>
            </button>
          </li>
        </ul>
      </Card>
    </>
  );
}
