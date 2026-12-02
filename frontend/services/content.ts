import type { Cluster } from "@/models";
import { request } from "./http";

export const listClusters = () => request<Cluster[]>("/content/clusters");
export const getCluster = (id: string) => request<Cluster>(`/content/clusters/${id}`);
