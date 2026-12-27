export async function analyzeSite(url, fetchImpl = fetch) {
  const response = await fetchImpl("/api/analyze-site", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    throw new Error(data?.message || "Не удалось выполнить анализ сайта.");
  }

  if (
    !data ||
    !Array.isArray(data.recommendations) ||
    data.recommendations.length !== 5
  ) {
    throw new Error("Сервер вернул ответ без пяти рекомендаций.");
  }

  return data;
}
