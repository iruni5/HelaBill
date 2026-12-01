import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { Button } from "@/design-system/Button";
import { InputField, SelectField } from "@/design-system/Field";
import { ErrorState } from "@/design-system/States";
import { currentLang, setLanguage } from "@/i18n";
import { AuthLayout } from "../components/AuthLayout";
import { PasswordField } from "../components/PasswordField";
import { useAuth, useAuthAction } from "../hooks";
import { registerSchema } from "../schemas";
import type { RegisterValues } from "../schemas";

export default function RegisterPage() {
  const { t } = useTranslation();
  const auth = useAuth();
  const navigate = useNavigate();
  const { run, error, pending } = useAuthAction(async (values: RegisterValues) => {
    const { needsVerification } = await auth.signUp({
      email: values.email,
      password: values.password,
      displayName: values.displayName,
      language: values.language,
    });
    await setLanguage(values.language);
    navigate(needsVerification ? "/login?registered=1" : "/dashboard", { replace: true });
  });
  const { register, handleSubmit, formState } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      displayName: "",
      email: "",
      password: "",
      confirmPassword: "",
      language: currentLang(),
    },
  });
  const fieldError = (key?: string) => (key ? t(key) : undefined);

  return (
    <AuthLayout
      light={t("auth.registerLight")}
      bold={t("auth.registerBold")}
      footer={
        <>
          {t("auth.haveAccount")}{" "}
          <Link to="/login" className="font-medium text-accent-text underline">
            {t("auth.login")}
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit((v) => run(v))} noValidate className="flex flex-col gap-4">
        <InputField
          label={`${t("auth.displayName")} (${t("common.optional")})`}
          autoComplete="name"
          error={fieldError(formState.errors.displayName?.message)}
          {...register("displayName")}
        />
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
        <SelectField
          label={t("auth.language")}
          options={[
            { value: "en", label: t("lang.enFull") },
            { value: "si", label: t("lang.siFull") },
            { value: "ta", label: t("lang.taFull") },
          ]}
          {...register("language")}
        />
        {error ? <ErrorState title={error} /> : null}
        <Button type="submit" block loading={pending}>
          {t("auth.register")}
        </Button>
      </form>
    </AuthLayout>
  );
}
