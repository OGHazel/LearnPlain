import type { Me } from "@/models";
import { request } from "./http";

export const login = (username: string, password: string) =>
  request<{ username: string }>("/auth/login", { method: "POST", body: { username, password }, redirectOn401: false });
export const logout = () => request("/auth/logout", { method: "POST" });
export const me = () => request<Me>("/auth/me", { redirectOn401: false });
export const checkLink = (uid: string, token: string) =>
  request<{ valid: boolean; username: string | null }>("/auth/check-token", { method: "POST", body: { uid, token } });
export const setPassword = (uid: string, token: string, password: string) =>
  request<{ username: string }>("/auth/set-password", { method: "POST", body: { uid, token, password } });
