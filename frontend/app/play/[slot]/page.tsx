import PlayView from "@/views/play/PlayView";

export default async function Page({ params, searchParams }:
  { params: Promise<{ slot: string }>; searchParams: Promise<{ tier?: string }> }) {
  const { slot } = await params; const { tier } = await searchParams;
  return <PlayView slotId={slot} tier={Number(tier) || 1} />;
}
