import type { ServerVersion } from "@/models/version";
import { request } from "./http";

export const serverVersion = () => request<ServerVersion>("/version", { redirectOn401: false });
