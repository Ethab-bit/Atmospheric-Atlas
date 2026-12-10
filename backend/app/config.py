"""Environment-based configuration. All settings can be overridden with ATLAS_* env vars."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ATLAS_", env_file=".env", extra="ignore")

    # Branding is configurable so the platform is not tied to one company name.
    brand_name: str = "Atmospheric Atlas"
    brand_org: str = "ATG"

    database_url: str = "postgresql+psycopg://atlas:atlas@localhost:5432/atlas"
    data_dir: Path = Path(__file__).resolve().parents[1] / "data"

    # Cache time-to-live for remote time series, in hours. NOAA nClimDiv updates monthly.
    cache_ttl_hours: int = 24 * 7
    http_timeout_s: float = 90.0
    http_user_agent: str = "AtmosphericAtlas/0.1 (research platform)"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Upstream endpoints (kept here so they are documented and swappable).
    cag_base: str = "https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance"
    ncei_access_base: str = "https://www.ncei.noaa.gov/access/services/data/v1"
    ghcnd_stations_url: str = "https://noaa-ghcn-pds.s3.amazonaws.com/ghcnd-stations.txt"
    ghcnd_inventory_url: str = "https://noaa-ghcn-pds.s3.amazonaws.com/ghcnd-inventory.txt"
    igra_base: str = "https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive"
    prism_base: str = "https://services.nacse.org/prism/data/get"
    census_states_url: str = "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_state_5m.zip"
    awdb_base: str = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1"
    usgs_ogc_base: str = "https://api.waterdata.usgs.gov/ogcapi/v0"
    wbd_base: str = "https://hydro.nationalmap.gov/arcgis/rest/services/wbd/MapServer"
    census_counties_url: str = "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_county_5m.zip"

    # Demonstration markets loaded by default (postal codes). Any CONUS state works.
    demo_states: list[str] = ["UT", "CO", "ID"]

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.cache_dir.mkdir(parents=True, exist_ok=True)
    return s
