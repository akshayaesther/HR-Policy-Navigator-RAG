import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import AssistantPage from "./pages/AssistantPage.jsx";
import QualityPage from "./pages/QualityPage.jsx";
import StatusPage from "./pages/StatusPage.jsx";
import DocumentsPage from "./pages/DocumentsPage.jsx";

const NAV = [
  { to: "/assistant", label: "Assistant" },
  { to: "/documents", label: "Documents" },
  { to: "/quality", label: "Quality" },
  { to: "/status", label: "Status" },
];

/** App shell: top navigation plus the page for the current address. */
export default function App() {
  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:p-2">
        Skip to content
      </a>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <span className="text-base font-semibold text-slate-900">HR Policy Navigator</span>
          <nav aria-label="Main" className="flex gap-1">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `rounded-lg px-3 py-1.5 text-sm font-medium ${isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"}`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-4 py-8">
        <Routes>
          <Route path="/" element={<Navigate to="/assistant" replace />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/quality" element={<QualityPage />} />
          <Route path="/status" element={<StatusPage />} />
          <Route path="*" element={<Navigate to="/assistant" replace />} />
        </Routes>
      </main>
    </div>
  );
}
