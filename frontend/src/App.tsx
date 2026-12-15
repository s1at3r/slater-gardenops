import { useEffect, useState } from "react";
import { type Profile } from "./api";
import { useApi } from "./hooks";
import { Beds } from "./pages/Beds";
import { Care } from "./pages/Care";
import { Dashboard } from "./pages/Dashboard";
import { Greenhouse } from "./pages/Greenhouse";
import { Harvests } from "./pages/Harvests";
import { Planner } from "./pages/Planner";
import { Seeds } from "./pages/Seeds";
import { Settings } from "./pages/Settings";
import { Weather } from "./pages/Weather";

const PAGES = [
  { id: "dashboard", title: "Dashboard", icon: "🏡" },
  { id: "beds", title: "Fields & beds", icon: "🪴" },
  { id: "planner", title: "Crop planner", icon: "🗓️" },
  { id: "seeds", title: "Seed inventory", icon: "🫘" },
  { id: "harvests", title: "Harvests", icon: "🧺" },
  { id: "care", title: "Water & feed", icon: "💧" },
  { id: "weather", title: "Weather & field", icon: "🌦️" },
  { id: "greenhouse", title: "Greenhouse", icon: "🌡️" },
  { id: "settings", title: "Settings", icon: "⚙️" },
] as const;
type PageId = (typeof PAGES)[number]["id"];

function currentPage(): PageId {
  const hash = window.location.hash.replace("#", "");
  return (PAGES.find((p) => p.id === hash)?.id ?? "dashboard") as PageId;
}

export function App() {
  const [page, setPage] = useState<PageId>(currentPage);
  const profile = useApi<Profile>("/api/profile");

  useEffect(() => {
    const onHash = () => setPage(currentPage());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const title = PAGES.find((p) => p.id === page)?.title;

  return (
    <div className="app">
      <nav className="sidebar no-print">
        <div className="brand">
          <span>🌱</span>
          <div>
            <strong>GardenOps</strong>
            <div className="small">{profile.data?.name ?? ""}</div>
          </div>
        </div>
        {PAGES.map((p) => (
          <a key={p.id} href={`#${p.id}`} className={page === p.id ? "active" : ""}>
            <span aria-hidden>{p.icon}</span> {p.title}
          </a>
        ))}
        <a className="repo small" href="https://github.com/s1at3r/slater-gardenops" target="_blank" rel="noreferrer">
          Open source · MIT
        </a>
      </nav>
      <main>
        <header className="no-print">
          <h1>{title}</h1>
        </header>
        {profile.error && (
          <p className="error">
            Can't reach the GardenOps API ({profile.error}). Is the backend running?
          </p>
        )}
        {page === "dashboard" && <Dashboard profile={profile.data} />}
        {page === "beds" && <Beds />}
        {page === "planner" && <Planner profile={profile.data} />}
        {page === "seeds" && <Seeds />}
        {page === "harvests" && <Harvests />}
        {page === "care" && <Care />}
        {page === "weather" && <Weather />}
        {page === "greenhouse" && <Greenhouse profile={profile.data} />}
        {page === "settings" && <Settings profile={profile.data} onSaved={() => void profile.reload()} />}
      </main>
    </div>
  );
}
