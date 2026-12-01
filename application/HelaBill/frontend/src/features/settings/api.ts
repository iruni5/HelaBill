import { api } from "@/api/client";
import type { Lang, Me, Premises } from "@/api/types";

export const getMe = () => api<Me>("/api/v1/me");

export const updateMe = (body: { display_name?: string; preferred_language?: Lang }) =>
  api<Me>("/api/v1/me", { method: "PATCH", body });

export const deleteMe = () =>
  api<{ status: string }>("/api/v1/me", { method: "DELETE", body: { confirm: "DELETE" } });

export const listPremises = () => api<{ items: Premises[] }>("/api/v1/premises");

export const createPremises = (body: {
  nickname: string;
  utility?: "CEB" | "LECO";
  account_ref?: string;
}) => api<Premises>("/api/v1/premises", { method: "POST", body });
