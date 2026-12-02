import ClusterView from "@/views/cluster/ClusterView";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ClusterView id={id} />;
}
