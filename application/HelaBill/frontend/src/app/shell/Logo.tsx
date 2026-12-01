import { Link } from "react-router";
import { Zap } from "lucide-react";

export function Logo({ to = "/" }: { to?: string }) {
  return (
    <Link to={to} className="inline-flex min-h-11 items-center gap-2" aria-label="HelaBill">
      <span className="flex h-8 w-8 items-center justify-center rounded-icon bg-panel-strong">
        <Zap size={16} className="text-accent" aria-hidden />
      </span>
      <span className="text-[17px] font-semibold tracking-tight text-text-1">
        Hela<span className="font-light">Bill</span>
      </span>
    </Link>
  );
}
