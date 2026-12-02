import type { Progress } from "@/models";
import { request } from "./http";

export const summary = () => request<Progress>("/progress/summary");
