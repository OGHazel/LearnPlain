import LearnView from "@/views/learn/LearnView";

type Search = { art?: string; szenario?: string; code?: string; lektion?: string; verben?: string; stapel?: string };

export default async function Page({ searchParams }: { searchParams: Promise<Search> }) {
  const { art = "daily", szenario = "", code = "", lektion = "", verben = "", stapel = "" } = await searchParams;
  return <LearnView key={`${art}:${szenario}:${code}:${lektion}:${verben}:${stapel}`} art={art} scenario={szenario} code={code}
    lektion={lektion} verben={verben} stapel={stapel} />;
}
