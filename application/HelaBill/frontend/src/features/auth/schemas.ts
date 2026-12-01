import { z } from "zod";

/**
 * Form schemas. Messages are i18n keys, translated where they are shown. Client-side checks
 * are for usability only; Supabase/the API enforce the real rules (§9).
 */
export const PASSWORD_MIN = 10;

const email = z.string().trim().email("auth.validation.emailInvalid");
const password = z.string().min(PASSWORD_MIN, "auth.validation.passwordMin");

export const loginSchema = z.object({
  email,
  password: z.string().min(1, "billForm.validation.required"),
});

export const registerSchema = z
  .object({
    displayName: z.string().trim().max(80, "auth.validation.nameMax").optional(),
    email,
    password,
    confirmPassword: z.string(),
    language: z.enum(["en", "si", "ta"]),
  })
  .refine((v) => v.password === v.confirmPassword, {
    path: ["confirmPassword"],
    message: "auth.validation.passwordsMismatch",
  });

export const forgotSchema = z.object({ email });

export const resetSchema = z
  .object({ password, confirmPassword: z.string() })
  .refine((v) => v.password === v.confirmPassword, {
    path: ["confirmPassword"],
    message: "auth.validation.passwordsMismatch",
  });

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;
export type ForgotValues = z.infer<typeof forgotSchema>;
export type ResetValues = z.infer<typeof resetSchema>;
