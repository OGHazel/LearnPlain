import SetPasswordView from "@/views/auth/SetPasswordView";

export default async function Page({ searchParams }: { searchParams: Promise<{ uid?: string; token?: string }> }) {
  const { uid = "", token = "" } = await searchParams;
  return <main><h1>Passwort festlegen</h1><SetPasswordView uid={uid} token={token} /></main>;
}
