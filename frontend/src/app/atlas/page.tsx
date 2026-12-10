"use client";

import Link from "next/link";
import { AtlasMap } from "@/components/atlas-map";
import { ProvenanceLine } from "@/components/provenance";
import { ErrorNote, Loading, PageTitle } from "@/components/states";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { supportsSeries, useNormals, useSummary } from "@/lib/hooks";
import { useAtlas } from "@/lib/store";
import { fmt, pct, unitLabel } from "@/lib/utils";

export default function AtlasPage() {
  const { region, compare, toggleCompare } = useAtlas();
  const { data: s, isLoading, error } = useSummary();
  const { data: n, isLoading: nl } = useNormals();
  const inCompare = region && compare.some((c) => c.id === region.id);
  return (
    <div>
      <PageTitle title="Atmospheric Atlas" subtitle="Select states or counties, draw custom polygons, toggle layers and inspect locations. Layers marked planned are not yet connected to data." />
      <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
        <AtlasMap height="calc(100vh - 10.5rem)" />
        <div className="space-y-3">
          <Card>
            <CardHeader title="Selection" />
            <CardBody className="space-y-2 text-xs">
              {!region ? <span className="text-muted">Click a county or state, search, or draw a region.</span> : (
                <>
                  <div className="text-sm font-medium">{region.name}</div>
                  <div className="text-muted">{region.kind} · {region.code}</div>
                  <div className="flex flex-wrap gap-2 pt-1">
                    <Button size="sm" variant="outline" onClick={() => toggleCompare(region)}>{inCompare ? "Remove from comparison" : "Add to comparison"}</Button>
                    {supportsSeries(region) && <Button size="sm" variant="outline" asChild><Link href="/history">Historical analysis</Link></Button>}
                  </div>
                </>
              )}
            </CardBody>
          </Card>
          {region && (
            <Card>
              <CardHeader title="1991–2020 normals" subtitle="PRISM 4 km, area-weighted" />
              <CardBody className="text-xs">
                {nl && <Loading label="Computing zonal statistics…" />}
                {n && (
                  <div className="space-y-1">
                    <Row k="Annual precipitation" v={`${fmt(n.annual_ppt.value)} ${unitLabel(n.units.ppt)}`} />
                    <Row k="Cell range" v={`${fmt(n.annual_ppt.min)}–${fmt(n.annual_ppt.max)} ${unitLabel(n.units.ppt)}`} />
                    <Row k="Mean temperature" v={`${fmt(n.annual_tmean.value)} ${unitLabel(n.units.tmean)}`} />
                    <Row k="Grid cells" v={n.annual_ppt.n_cells.toLocaleString()} />
                    <ProvenanceLine p={n.provenance} period="1991–2020" />
                  </div>
                )}
              </CardBody>
            </Card>
          )}
          {region && supportsSeries(region) && (
            <Card>
              <CardHeader title="Selected period" subtitle={s ? `${s.period.start} to ${s.period.end}` : undefined} />
              <CardBody className="text-xs">
                {isLoading && <Loading />}
                {error && <ErrorNote error={error} />}
                {s && (
                  <div className="space-y-1">
                    <Row k="Mean annual precipitation" v={`${fmt(s.annual_precipitation.distribution.mean)} ${unitLabel(s.annual_precipitation.units)}`} />
                    <Row k="Driest / wettest year" v={`${fmt(s.annual_precipitation.distribution.min)} / ${fmt(s.annual_precipitation.distribution.max)}`} />
                    <Row k="Mean temperature" v={`${fmt(s.annual_temperature.distribution.mean)} ${unitLabel(s.annual_temperature.units)}`} />
                    <Row k="Months in severe drought" v={pct(s.drought.fraction_severe_or_worse)} />
                    <ProvenanceLine p={s.annual_precipitation.provenance} />
                  </div>
                )}
              </CardBody>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return <div className="flex justify-between gap-3"><span className="text-muted">{k}</span><span className="tabular text-right">{v}</span></div>;
}
