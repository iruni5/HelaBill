import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router";
import { Button } from "@/design-system/Button";
import { InputField } from "@/design-system/Field";
import { ErrorState, SuccessNotice } from "@/design-system/States";
import { AuthLayout } from "../components/AuthLayout";
import { PasswordField } from "../components/PasswordField";
import { useAuth, useAuthAction } from "../hooks";
import { loginSchema } from "../schemas";
import type { LoginValues } from "../schemas";

export default function LoginPage() {
  const { t } = useTranslation();
  const auth = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [params] = useSearchParams();
  const from = (location.state as { from?: string } | null)?.from ?? "/dashboard";
  const { run, error, pending } = useAuthAction(auth.signIn);
  const { register, handleSubmit, formState } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });
  const fieldError = (key?: string) => (key ? t(key) : undefined);

  const onSubmit = handleSubmit(async (values) => {
    if (await run(values.email, values.password)) navigate(from, { replace: true });
  });

  return (
    <AuthLayout
      light={t("auth.loginLight")}
      bold={t("auth.loginBold")}
      footer={
        <>
          {t("auth.noAccount")}{" "}
          <Link to="/register" className="font-medium text-accent-text underline">
            {t("auth.register")}
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
        {params.get("verified") ? <SuccessNotice>{t("auth.verified")}</SuccessNotice> : null}
        {params.get("registered") ? <SuccessNotice>{t("auth.checkEmail")}</SuccessNotice> : null}
        <InputField
          label={t("auth.email")}
          type="email"
          autoComplete="email"
          inputMode="email"
          error={fieldError(formState.errors.email?.message)}
          {...register("email")}
        />
        <PasswordField
          label={t("auth.password")}
          autoComplete="current-password"
          error={fieldError(formState.errors.password?.message)}
          {...register("password")}
        />
        {error ? <ErrorState title={error} /> : null}
        <Button type="submit" block loading={pending}>
          {t("auth.login")}
        </Button>
        <Link to="/forgot-password" className="t-small self-center text-text-2 underline">
          {t("auth.forgot")}
        </Link>
      </form>
    </AuthLayout>
  );
}
