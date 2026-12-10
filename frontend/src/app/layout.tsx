import type { Metadata } from "next";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";
import { Sidebar } from "@/components/sidebar";
import { TopBar } from "@/components/topbar";
import { AtlasProvider } from "@/lib/store";

const BRAND = process.env.NEXT_PUBLIC_BRAND_NAME ?? "Atmospheric Atlas";

export const metadata: Metadata = {
  title: BRAND,
  description: "Historical atmospheric, meteorological and hydrological intelligence with full data provenance.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full">
        <AtlasProvider>
          <Sidebar brand={BRAND} />
          <div className="graticule flex min-w-0 flex-1 flex-col">
            <TopBar />
            <main className="flex-1 px-5 py-5">{children}</main>
          </div>
        </AtlasProvider>
      </body>
    </html>
  );
}
