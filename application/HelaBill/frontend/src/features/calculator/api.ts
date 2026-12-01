import { api } from "@/api/client";
import type { Calculation, CalculatorRequest } from "@/api/types";

/** Public estimate; the API stores nothing (§4). */
export const calculate = (body: CalculatorRequest) =>
  api<Calculation>("/api/v1/calculator", { method: "POST", body, auth: false });
