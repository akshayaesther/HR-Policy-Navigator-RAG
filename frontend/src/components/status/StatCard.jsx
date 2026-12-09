import { motion } from "framer-motion";

/** One number with a label and a short explanation. `delay` staggers the rise-in between cards. */
export default function StatCard({ label, value, hint, delay = 0 }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 18 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay, ease: [0.22, 1, 0.36, 1] }}
      className="glass relative overflow-hidden rounded-panel p-6 shadow-lift"
    >
      <span aria-hidden="true" className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-accent via-primary-fill to-secondary" />
      <p className="text-xs font-bold uppercase tracking-[0.12em] text-muted">{label}</p>
      <p className="mt-3 font-display text-4xl font-semibold tabular-nums text-ink sm:text-5xl">{value}</p>
      {hint && <p className="mt-3 text-sm text-muted">{hint}</p>}
    </motion.div>
  );
}
