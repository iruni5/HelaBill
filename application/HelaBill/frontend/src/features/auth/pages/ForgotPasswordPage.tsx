import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { Button } from "@/design-system/Button";
import { InputField } from "@/design-system/Field";
import { ErrorState, SuccessNotice } from "@/design-system/States";
import { AuthLayout } from "../components/AuthLayout";
import { useAuth, useAuthAction } from "../hooks";
import { forgotSchema } from "../schemas";
import type { ForgotValues } from "../schemas";

export default function ForgotPasswordPage() {
  const { t } = useTranslation();
  const auth = useAuth();
  const [sent, setSent] = useState(false);
  const { run, error, pending } = useAuthAction(auth.requestPasswordReset);
  const { register, handleSubmit, formState } = useForm<ForgotValues>({
    resolver: zodResolver(forgotSchema),
    defaultValues: { email: "" },
  });

  const onSubmit = handleSubmit(async ({ email }) => {
    if (await run(email)) setSent(true);
  });

  return (
    <AuthLayout
      light={t("auth.forgotLight")}
      bold={t("auth.forgotBold")}
      footer={
        <Link to="/login" className="underline">
          {t("auth.login")}
        </Link>
      }
    >
      {sent ? (
        <SuccessNotice>{t("auth.resetSent")}</SuccessNotice>
      ) : (
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
          <InputField
            label={t("auth.email")}
            type="email"
            autoComplete="email"
            inputMode="email"
            error={formState.errors.email?.message ? t(formState.errors.email.message) : undefined}
            {...register("email")}
          />
          {error ? <ErrorState title={error} /> : null}
          <Button type="submit" block loading={pending}>
            {t("auth.sendReset")}
          </Button>
        </form>
      )}
    </AuthLayout>
  );
}
