import { motion } from "framer-motion";
import CompassRose from "../brand/CompassRose.jsx";

export const EXAMPLE_QUESTIONS = [
  "How many paid annual leave days do full-time employees get?",
  "What was the carryover limit under the first leave policy?",
  "What is the Core HDHP family out-of-pocket maximum?",
];

/** Hero shown before the first question: a faint compass rose and three example questions. */
export default function EmptyState({ onPick }) {
  return (
    <section aria-label="Getting started" className="glass relative overflow-hidden rounded-panel px-6 py-12 text-center shadow-lift sm:px-10 sm:py-16">
      <CompassRose className="rose-drift pointer-events-none absolute left-1/2 top-1/2 h-[30rem] w-[30rem] max-w-none -translate-x-1/2 -translate-y-1/2 text-primary opacity-[0.1]" />
      <div className="relative">
        <h2 className="mx-auto max-w-xl text-3xl font-semibold text-ink sm:text-4xl">Find your bearings in the policies</h2>
        <p className="mx-auto mt-3 max-w-lg text-sm text-muted sm:text-base">
          No questions yet. Pick an example to fill the question box, or write your own below.
        </p>
        <ul className="mx-auto mt-8 grid max-w-xl gap-3">
          {EXAMPLE_QUESTIONS.map((q, i) => (
            <motion.li
              key={q}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.08 * i + 0.1, duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
            >
              <button
                type="button"
                onClick={() => onPick(q)}
                className="group flex w-full items-center justify-between gap-4 rounded-card border border-line bg-surface px-5 py-3.5 text-left text-sm font-semibold text-ink transition-all duration-200 hover:-translate-y-0.5 hover:border-accent hover:bg-surface-hover"
              >
                <span>{q}</span>
                <span aria-hidden="true" className="text-accent-text transition-transform group-hover:translate-x-1">→</span>
              </button>
            </motion.li>
          ))}
        </ul>
      </div>
    </section>
  );
}
