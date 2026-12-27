import { motion, useReducedMotion } from "framer-motion";

export default function AnalysisVisual({ active = false }) {
  const reduceMotion = useReducedMotion();

  return (
    <div className="analysis-visual" aria-hidden="true">
      <div className="analysis-visual__glow" />
      <motion.div
        className="browser-window"
        initial={reduceMotion ? false : { opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.55, ease: "easeOut" }}
      >
        <div className="browser-window__chrome">
          <span className="browser-window__dots">
            <i />
            <i />
            <i />
          </span>
          <span className="browser-window__address">публичный адрес страницы</span>
        </div>
        <div className="browser-window__page">
          <div className="page-skel page-skel--nav">
            <span />
            <span />
            <span />
          </div>
          <div className="page-skel page-skel--hero">
            <b />
            <em />
            <em className="short" />
          </div>
          <div className="page-skel page-skel--grid">
            <span />
            <span />
            <span />
          </div>
          <div className="page-skel page-skel--copy">
            <em />
            <em />
            <em className="short" />
          </div>
          {!reduceMotion && (
            <motion.div
              className={`scan-beam${active ? " is-active" : ""}`}
              animate={{ top: ["8%", "86%", "8%"] }}
              transition={{
                duration: active ? 2.4 : 5.6,
                repeat: Infinity,
                ease: "easeInOut",
              }}
            />
          )}
        </div>
      </motion.div>
      <ul className="analysis-visual__tags">
        <li>Содержание</li>
        <li>HTML-структура</li>
        <li>Рекомендации</li>
      </ul>
    </div>
  );
}
