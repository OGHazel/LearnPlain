"use client";
import { useState } from "react";
import * as auth from "@/services/auth";

export function useLogin() {
  const [username, setUsername] = useState(""); const [password, setPassword] = useState(""); const [error, setError] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError("");
    try { await auth.login(username, password); window.location.href = "/"; }
    catch (ex: any) { setError(ex.message); }
  }
  return { username, setUsername, password, setPassword, error, submit };
}
