import type { Overview, Progress } from "@/models";
import { request } from "./http";

export const summary = () => request<Progress>("/progress/summary");
export const overview = () => request<Overview>("/progress/overview");
