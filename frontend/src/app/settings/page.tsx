"use client";

import useSWR from "swr";
import { PageTitle } from "@/components/states";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { fetcher } from "@/lib/api";
import { useAtlas } from "@/lib/store";

export default function Settings() {
  const { units, setUnits } = useAtlas();
  const { data } = useSWR<{ brand_name: string; brand_org: string; demo_states: string[] }>("/api/config", fetcher);
  return (
    <div className="max-w-3xl space-y-4">
      <PageTitle title="Settings" />
      <Card>
        <CardHeader title="Display units" />
        <CardBody className="flex gap-4 text-xs">
          {(["imperial", "metric"] as const).map((u) => (
            <label key={u} className="flex items-center gap-2"><input type="radio" checked={units === u} onChange={() => setUnits(u)} className="accent-[#5b8def]" />
              {u === "imperial" ? "US customary (in, °F, ft)" : "Metric (mm, °C, m)"}</label>
          ))}
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Branding and deployment" subtitle="Configured through environment variables; see README.md" />
        <CardBody className="space-y-1 text-xs">
          <div><span className="text-muted">Brand name (API): </span>{data?.brand_name}</div>
          <div><span className="text-muted">Organisation: </span>{data?.brand_org}</div>
          <div><span className="text-muted">Demonstration markets: </span>{data?.demo_states.join(", ")}</div>
          <div><span className="text-muted">Basemap style: </span>{process.env.NEXT_PUBLIC_BASEMAP_STYLE ?? "https://tiles.openfreemap.org/styles/dark (default)"}</div>
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Accounts and access" />
        <CardBody className="text-xs text-muted">User accounts, organisations and API keys are planned. This build is single-user and intended for local use.</CardBody>
      </Card>
    </div>
  );
}
