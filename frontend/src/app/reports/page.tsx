"use client";

import { FileDown, FileText } from "lucide-react";
import { PageTitle, NoRegion } from "@/components/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { qs } from "@/lib/api";
import { supportsSeries } from "@/lib/hooks";
import { useAtlas } from "@/lib/store";

const SECTIONS: [string, boolean][] = [
  ["Executive summary (template text generated from retrieved values)", true], ["Geographic overview", true], ["Historical precipitation analysis", true],
  ["Seasonal patterns", true], ["Temperature", true], ["Drought history (PDSI)", true], ["PRISM 1991–2020 normals", true], ["Data coverage", true],
  ["Data limitations", true], ["Source references with retrieval timestamps", true], ["Water resource information", false], ["Regional comparisons", false],
  ["Maps", false], ["AI-written narrative with citations", false],
];

export default function Reports() {
  const { region, range, units } = useAtlas();
  const url = region ? `/api/reports/region/${region.id}.pdf?${qs({ start: range.start, end: range.end, units })}` : null;
  return (
    <div className="space-y-4">
      <PageTitle title="Reports" subtitle="Generate a PDF assessment for the selected region and period. All numbers are computed from retrieved source data; the narrative is fixed-template text, not AI-generated." />
      {!region ? <NoRegion /> : !supportsSeries(region) ? (
        <div className="text-xs text-warn">PDF reports currently require a state or county (custom polygons lack monthly series).</div>
      ) : (
        <Card>
          <CardHeader title="Region assessment report" subtitle={`${region.name} · ${range.start} to ${range.end} · ${units}`} />
          <CardBody className="flex flex-wrap items-center gap-3">
            <Button asChild><a href={url!} target="_blank" rel="noreferrer"><FileDown size={14} /> Generate PDF</a></Button>
            <span className="text-xs text-muted">First generation for a new region can take ~30 s while PRISM normals are downloaded and averaged.</span>
          </CardBody>
        </Card>
      )}
      <Card>
        <CardHeader title="Report contents" />
        <CardBody className="grid gap-1.5 text-xs md:grid-cols-2">
          {SECTIONS.map(([s, ok]) => (
            <div key={s} className="flex items-center gap-2"><FileText size={12} className="text-muted" />{s}{!ok && <Badge tone="warn">planned</Badge>}</div>
          ))}
        </CardBody>
      </Card>
    </div>
  );
}
