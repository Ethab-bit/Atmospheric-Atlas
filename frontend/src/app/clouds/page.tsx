import Link from "next/link";
import { Planned } from "@/components/planned";
import { PageTitle } from "@/components/states";

export default function Clouds() {
  return (
    <div className="space-y-4">
      <PageTitle title="Cloud Intelligence" subtitle="Research module for historical cloud characteristics. Not yet connected to data." />
      <div className="rounded-md border border-border bg-panel p-3 text-xs text-muted">
        Available today from observed soundings (<Link href="/profiles" className="text-accent">Atmospheric Profiles</Link>): lifting condensation level, freezing level,
        −10 °C and −20 °C level heights, precipitable water and inversions. These describe the thermodynamic environment, not clouds themselves.
      </div>
      <Planned title="Cloud cover, phase and top properties"
        description="Satellite-derived cloud frequency, cloud-top height/temperature and phase climatologies, plus reanalysis liquid and ice water content. Satellite retrievals have known biases (thin cirrus, multilayer cloud, snow-covered terrain) and coarse revisit for polar orbiters; each product will be documented with its validation literature before display."
        sources={["NOAA GOES-R ABI L2 cloud products (AWS Open Data)", "NASA MODIS MOD06/MYD06 (Earthdata login)", "ECMWF ERA5 (cloud liquid/ice water, total cloud cover)", "IGRA2 soundings (moisture profiles)"]}
        prerequisites={["Subsetting pipeline to Zarr for the demo region", "Seasonal climatology method reviewed by an atmospheric scientist", "Clear labelling of satellite retrieval vs reanalysis vs observation"]} />
      <Planned title="Suitability assessments"
        description="Deliberately not built. No cloud-seeding effectiveness or suitability score will be shown until a documented methodology exists and has been independently reviewed by qualified atmospheric scientists."
        sources={["Published seeding-evaluation literature (e.g. SNOWIE, WMO peer-reviewed assessments)"]}
        prerequisites={["Written methodology", "Independent scientific review", "Validation against held-out observations"]} />
    </div>
  );
}
