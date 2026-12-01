import { useTranslation } from "react-i18next";
import { FlaskConical } from "lucide-react";
import { Badge } from "@/design-system/Badge";
import { useAuth } from "@/features/auth/context";

/** Visible whenever the app runs on local development auth instead of Supabase. */
export function DevModeBadge() {
  const { t } = useTranslation();
  const { mode } = useAuth();
  if (mode !== "local") return null;
  return (
    <Badge tone="warn" icon={<FlaskConical size={12} aria-hidden />}>
      {t("app.devMode")}
    </Badge>
  );
}
