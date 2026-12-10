import { Card, CardBody } from "./ui/card";
import { Badge } from "./ui/badge";

/** Honest placeholder for modules that are not built yet. Never shows numbers. */
export function Planned({ title, description, sources, prerequisites }: {
  title: string; description: string; sources: string[]; prerequisites?: string[];
}) {
  return (
    <Card className="border-dashed">
      <CardBody>
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold">{title}</h3>
          <Badge tone="warn">Planned</Badge>
        </div>
        <p className="mt-2 max-w-3xl text-xs leading-relaxed text-muted">{description}</p>
        <div className="mt-3 grid gap-4 text-xs md:grid-cols-2">
          <div>
            <div className="mb-1 text-[10px] uppercase tracking-wider text-muted">Intended data sources</div>
            <ul className="list-disc space-y-0.5 pl-4">{sources.map((s) => <li key={s}>{s}</li>)}</ul>
          </div>
          {prerequisites && (
            <div>
              <div className="mb-1 text-[10px] uppercase tracking-wider text-muted">Before it can ship</div>
              <ul className="list-disc space-y-0.5 pl-4">{prerequisites.map((s) => <li key={s}>{s}</li>)}</ul>
            </div>
          )}
        </div>
        <p className="mt-3 text-[10px] text-muted">No values are displayed for planned modules. See ROADMAP.md.</p>
      </CardBody>
    </Card>
  );
}
