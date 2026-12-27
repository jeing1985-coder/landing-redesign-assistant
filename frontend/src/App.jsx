import { useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { analyzeSite } from "./api.js";
import AnalysisVisual from "./AnalysisVisual.jsx";

const INITIAL_STATUS = "idle";

function formatRecommendations(result) {
  return [
    result.page_title || result.url,
    "",
    ...result.recommendations,
  ].join("\n");
}

export default function App() {
  const [url, setUrl] = useState("");
  const [status, setStatus] = useState(INITIAL_STATUS);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [copyMessage, setCopyMessage] = useState("");
  const requestIdRef = useRef(0);
  const resultsRef = useRef(null);

  const isLoading = status === "loading";

  async function handleSubmit(event) {
    event.preventDefault();
    if (isLoading) {
      return;
    }

    const trimmedUrl = url.trim();
    if (!trimmedUrl) {
      setError("Введите публичный адрес сайта.");
      setResult(null);
      setStatus("error");
      return;
    }

    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    setStatus("loading");
    setError("");
    setResult(null);
    setCopyMessage("");

    try {
      const data = await analyzeSite(trimmedUrl);
      if (requestId !== requestIdRef.current) {
        return;
      }
      setResult(data);
      setStatus("success");
      window.requestAnimationFrame(() => {
        if (typeof resultsRef.current?.scrollIntoView === "function") {
          resultsRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    } catch (requestError) {
      if (requestId !== requestIdRef.current) {
        return;
      }
      setError(requestError.message || "Не удалось выполнить анализ сайта.");
      setStatus("error");
    }
  }

  function handleReset() {
    requestIdRef.current += 1;
    setUrl("");
    setStatus(INITIAL_STATUS);
    setError("");
    setResult(null);
    setCopyMessage("");
    document.getElementById("site-url")?.focus();
  }

  async function handleCopy() {
    if (!result) {
      return;
    }
    try {
      await navigator.clipboard.writeText(formatRecommendations(result));
      setCopyMessage("Рекомендации скопированы.");
    } catch {
      setCopyMessage("Не удалось скопировать рекомендации.");
    }
  }

  return (
    <div className="app-shell">
      <header className="site-header">
        <p className="site-brand">Алхимия Кода</p>
      </header>

      <main>
        <section className="hero">
          <div className="hero-copy">
            <h1>ИИ-аудитор сайтов</h1>
            <p className="hero-lead">Раскройте потенциал вашего сайта</p>
            <p className="hero-note">
              Сервис читает содержание и структуру лендинга и предлагает пять
              конкретных рекомендаций по его улучшению.
            </p>
            <p className="hero-warning">
              Анализ проводится по содержанию и HTML-структуре страницы, без
              оценки скриншотов, цветов, шрифтов и расположения элементов.
            </p>

            <form className="analyze-form" onSubmit={handleSubmit}>
              <label htmlFor="site-url">Публичный адрес сайта</label>
              <div className="url-field">
                <input
                  id="site-url"
                  name="url"
                  type="url"
                  inputMode="url"
                  autoComplete="url"
                  placeholder="https://example.com"
                  value={url}
                  disabled={isLoading}
                  onChange={(event) => setUrl(event.target.value)}
                />
                <button type="submit" disabled={isLoading} className="gold-button">
                  Анализировать сайт
                </button>
              </div>
            </form>

            <div className="status-slot" aria-live="polite">
              {isLoading && (
                <p role="status">
                  Анализируем содержание и структуру страницы. Это может занять
                  немного времени.
                </p>
              )}
              {status === "error" && error && (
                <p role="alert">{error}</p>
              )}
            </div>
          </div>

          <AnalysisVisual active={isLoading} />
        </section>

        <AnimatePresence>
          {result && (
            <motion.section
              key={result.url}
              ref={resultsRef}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.28 }}
              className="results-panel"
              aria-labelledby="result-title"
            >
              <div className="results-inner">
                <p className="results-kicker">Результат анализа</p>
                <h2 id="result-title">{result.page_title || "Без названия"}</h2>
                <p className="results-url">{result.url}</p>
                <ul className="recommendations">
                  {result.recommendations.map((item, index) => (
                    <li key={`${index}-${item.slice(0, 32)}`}>{item}</li>
                  ))}
                </ul>
                <div className="results-actions">
                  <button type="button" onClick={handleCopy} className="gold-button">
                    Скопировать рекомендации
                  </button>
                  <button type="button" onClick={handleReset} className="ghost-button">
                    Новый анализ
                  </button>
                </div>
                {copyMessage && (
                  <p className="copy-status" role="status">
                    {copyMessage}
                  </p>
                )}
              </div>
            </motion.section>
          )}
        </AnimatePresence>
      </main>
    </div>
  );
}
