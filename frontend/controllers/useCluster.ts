"use client";
import { useEffect, useState } from "react";
import type { Cluster } from "@/models";
import { getCluster } from "@/services/content";

export function useCluster(id: string) {
  const [cluster, setCluster] = useState<Cluster | null>(null);
  useEffect(() => { getCluster(id).then(setCluster); }, [id]);
  return { cluster };
}
