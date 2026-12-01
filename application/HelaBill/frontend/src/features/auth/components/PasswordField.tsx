import { forwardRef, useState } from "react";
import type { InputHTMLAttributes } from "react";
import { useTranslation } from "react-i18next";
import { Eye, EyeOff } from "lucide-react";
import { InputField } from "@/design-system/Field";
import { IconButton } from "@/design-system/IconButton";

interface PasswordFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  hint?: string;
  error?: string;
}

/** Password input with a show/hide toggle. */
export const PasswordField = forwardRef<HTMLInputElement, PasswordFieldProps>(
  function PasswordField(props, ref) {
    const { t } = useTranslation();
    const [visible, setVisible] = useState(false);
    return (
      <InputField
        ref={ref}
        type={visible ? "text" : "password"}
        trailing={
          <IconButton
            label={visible ? t("auth.hidePassword") : t("auth.showPassword")}
            onClick={() => setVisible((v) => !v)}
            className="h-10 w-10 border-transparent bg-transparent"
          >
            {visible ? <EyeOff size={18} aria-hidden /> : <Eye size={18} aria-hidden />}
          </IconButton>
        }
        {...props}
      />
    );
  },
);
