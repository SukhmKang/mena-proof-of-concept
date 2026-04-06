import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import Config from "./pages/Config";
import Articles from "./pages/Articles";
import Reports from "./pages/Reports";

const NAV_LINKS = [
  { to: "/", label: "DASHBOARD", exact: true },
  { to: "/config", label: "CONFIG" },
  { to: "/articles", label: "ARTICLES" },
  { to: "/reports", label: "REPORTS" },
];

function NavBar() {
  return (
    <header className="border-b border-terminal-border bg-terminal-surface px-6 py-3 flex items-center gap-8 sticky top-0 z-50">
      <Link to="/" className="font-mono text-sm font-semibold text-terminal-amber-bright tracking-widest">
        INTEL//FEED
      </Link>
      <nav className="flex items-center gap-6">
        {NAV_LINKS.map(({ to, label, exact }) => (
          <NavLink
            key={to}
            to={to}
            end={exact}
            className={({ isActive }) =>
              `text-xs font-mono tracking-widest transition-colors ${
                isActive
                  ? "text-terminal-amber-bright"
                  : "text-terminal-dim hover:text-terminal-text"
              }`
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
    </header>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-terminal-bg flex flex-col">
        <NavBar />
        <main className="flex-1 overflow-auto">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/config" element={<Config />} />
            <Route path="/articles" element={<Articles />} />
            <Route path="/reports" element={<Reports />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
