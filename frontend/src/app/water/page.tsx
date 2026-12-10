import { Planned } from "@/components/planned";
import { PageTitle } from "@/components/states";

export default function Water() {
  return (
    <div className="space-y-4">
      <PageTitle title="Water Resources" subtitle="Links atmospheric observations with snowpack, streamflow and storage. Not yet connected to data." />
      <Planned title="Snowpack (SWE) and snow accumulation"
        description="Daily snow water equivalent and snow depth at SNOTEL sites, with median-relative percentages and water-year accumulation curves."
        sources={["USDA NRCS SNOTEL via AWDB REST API"]} prerequisites={["Network allowlist for wcc.sc.egov.usda.gov", "Water-year aggregation and site-period-of-record handling"]} />
      <Planned title="Watersheds, streamflow and reservoirs"
        description="HUC watershed selection, USGS daily streamflow with seasonal runoff, and Reclamation reservoir storage. Relationships with precipitation will be shown as observed series side by side; the module will not imply that precipitation converts fully to recoverable water (losses to evapotranspiration, infiltration and sublimation are large and variable)."
        sources={["USGS Watershed Boundary Dataset", "USGS Water Data APIs", "Bureau of Reclamation RISE", "US Drought Monitor", "NOAA National Water Model retrospective"]}
        prerequisites={["Watershed polygons in PostGIS", "Gauge-to-basin mapping", "Documentation of runoff-ratio caveats"]} />
    </div>
  );
}
