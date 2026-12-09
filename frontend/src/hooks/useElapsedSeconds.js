import { useEffect, useState } from "react";

/** Counts whole seconds while `running` is true; resets to 0 each time it starts. */
export default function useElapsedSeconds(running) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!running) return undefined;
    const startedAt = Date.now();
    setSeconds(0);
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - startedAt) / 1000)), 500);
    return () => clearInterval(timer);
  }, [running]);
  return seconds;
}
