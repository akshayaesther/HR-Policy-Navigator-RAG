import { AnimatePresence, motion } from "framer-motion";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import AssistantPage from "./pages/AssistantPage.jsx";
import QualityPage from "./pages/QualityPage.jsx";
import StatusPage from "./pages/StatusPage.jsx";
import DocumentsPage from "./pages/DocumentsPage.jsx";
import CompassLogo from "./components/brand/CompassLogo.jsx";
import ThemeToggle from "./components/brand/ThemeToggle.jsx";

const NAV = [
  { to: "/assistant", label: "Assistant" },
  { to: "/documents", label: "Documents" },
  { to: "/quality", label: "Quality" },
  { to: "/status", label: "Status" },
];

/** App shell: glass top bar with the logo, navigation and theme toggle, then the page for the current address. */
export default function App() {
  const location = useLocation();
  return (
    <div className="min-h-screen">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded-control focus:bg-accent-fill focus:px-4 focus:py-2 focus:font-semibold focus:text-on-accent"
      >
        Skip to content
      </a>
      <header className="glass sticky top-0 z-30 rounded-none border-x-0 border-t-0">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-gutter py-3">
          <NavLink to="/assistant" className="flex items-center gap-3 rounded-control" aria-label="HR Policy Navigator, home">
            <CompassLogo size={38} />
            <span className="leading-tight">
              <span className="block font-display text-xl font-semibold text-ink">Navigator</span>
              <span className="block text-xs font-medium uppercase tracking-[0.14em] text-muted">HR Policy</span>
            </span>
          </NavLink>
          <nav aria-label="Main" className="order-last -mx-1 flex w-full gap-1 overflow-x-auto px-1 pb-1 sm:order-none sm:mx-0 sm:w-auto sm:overflow-visible sm:pb-0">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `relative whitespace-nowrap rounded-full px-4 py-2 text-sm font-semibold transition-colors ${
                    isActive ? "bg-accent-soft text-ink ring-1 ring-inset ring-accent/60" : "text-muted hover:bg-surface-hover hover:text-ink"
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <ThemeToggle />
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-gutter py-section">
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
          >
            <Routes location={location}>
              <Route path="/" element={<Navigate to="/assistant" replace />} />
              <Route path="/assistant" element={<AssistantPage />} />
              <Route path="/documents" element={<DocumentsPage />} />
              <Route path="/quality" element={<QualityPage />} />
              <Route path="/status" element={<StatusPage />} />
              <Route path="*" element={<Navigate to="/assistant" replace />} />
            </Routes>
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  );
}
