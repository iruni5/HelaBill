import { useMutation } from "@tanstack/react-query";
import { calculate } from "./api";

export function useCalculate() {
  return useMutation({ mutationFn: calculate });
}
