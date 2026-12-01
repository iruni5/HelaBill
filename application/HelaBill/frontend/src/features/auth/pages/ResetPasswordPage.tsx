import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { Button } from "@/design-system/Button";
import { ErrorState } from "@/design-system/States";
import { AuthLayout } from "../components/AuthLayout";
import { PasswordField } from "../components/PasswordField";
import { useAuth, useAuthAction } from "../hooks";
import { resetSchema } from "../schemas";
import type { ResetValues } from "../schemas";

/** Landing page for Supabase's password-recovery link (the session comes from the URL). */
export default function ResetPasswordPage() {
  const { t } = useTranslation();
  const auth = useAuth();
  const navigate = useNavigate();
  const { run, error, pending } = useAuthAction(auth.updatePassword);
  const { register, handleSubmit, formState } = useForm<ResetValues>({
    resolver: zodResolver(resetSchema),
    defaultValues: { password: "", confirmPassword: "" },
  });
  const fieldError = (key?: string) => (key ? t(key) : undefined);

  const onSubmit = handleSubmit(async ({ password }) => {
    if (await run(password)) navigate("/dashboard", { replace: true });
  });

  return (
    <AuthLayout light={t("auth.resetLight")} bold={t("auth.resetBold")}>
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
        <PasswordField
          label={t("auth.newPassword")}
          autoComplete="new-password"
          hint={t("auth.passwordHint")}
          error={fieldError(formState.errors.password?.message)}
          {...register("password")}
        />
        <PasswordField
          label={t("auth.confirmPassword")}
          autoComplete="new-password"
          error={fieldError(formState.errors.confirmPassword?.message)}
          {...register("confirmPassword")}
        />
        {error ? <ErrorState title={error} /> : null}
        <Button type="submit" block loading={pending}>
          {t("auth.setPassword")}
        </Button>
      </form>
    </AuthLayout>
  );
}
