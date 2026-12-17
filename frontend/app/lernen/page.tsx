import LearnView from "@/views/learn/LearnView";

export default async function Page({ searchParams }: { searchParams: Promise<{ art?: string; szenario?: string; code?: string; lektion?: string }> }) {
  const { art = "daily", szenario = "", code = "", lektion = "" } = await searchParams;
  return <LearnView key={`${art}:${szenario}:${code}:${lektion}`} art={art} scenario={szenario} code={code} lektion={lektion} />;
}
