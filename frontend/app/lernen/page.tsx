import LearnView from "@/views/learn/LearnView";

export default async function Page({ searchParams }: { searchParams: Promise<{ art?: string; szenario?: string; code?: string }> }) {
  const { art = "daily", szenario = "", code = "" } = await searchParams;
  return <LearnView key={`${art}:${szenario}:${code}`} art={art} scenario={szenario} code={code} />;
}
