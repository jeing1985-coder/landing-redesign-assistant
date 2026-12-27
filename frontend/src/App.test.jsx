import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App.jsx";

const FIVE_RECOMMENDATIONS = [
  "Первая тестовая рекомендация для проверки интерфейса.",
  "Вторая тестовая рекомендация для проверки интерфейса.",
  "Третья тестовая рекомендация для проверки интерфейса.",
  "Четвёртая тестовая рекомендация для проверки интерфейса.",
  "Пятая тестовая рекомендация для проверки интерфейса.",
];

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("ИИ-аудитор сайтов", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("показывает форму и не отправляет запрос сам", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);

    expect(screen.getByRole("heading", { name: "ИИ-аудитор сайтов" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Анализировать сайт" })).toBeEnabled();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.queryByText(FIVE_RECOMMENDATIONS[0])).not.toBeInTheDocument();
  });

  it("показывает загрузку и затем пять рекомендаций", async () => {
    const user = userEvent.setup();
    const pending = deferred();
    const fetchMock = vi.fn(() => pending.promise);
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);
    await user.type(screen.getByLabelText("Публичный адрес сайта"), "https://example.com");
    await user.click(screen.getByRole("button", { name: "Анализировать сайт" }));

    expect(screen.getByRole("status")).toHaveTextContent("Анализируем содержание");
    expect(screen.getByRole("button", { name: "Анализировать сайт" })).toBeDisabled();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    pending.resolve({
      ok: true,
      json: async () => ({
        status: "ok",
        url: "https://example.com",
        page_title: "Тестовый лендинг",
        recommendations: FIVE_RECOMMENDATIONS,
      }),
    });

    expect(await screen.findByRole("heading", { name: "Тестовый лендинг" })).toBeInTheDocument();
    for (const item of FIVE_RECOMMENDATIONS) {
      expect(screen.getByText(item)).toBeInTheDocument();
    }
  });

  it("показывает ошибку сервера и не повторяет запрос", async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn(async () => ({
      ok: false,
      json: async () => ({
        status: "error",
        message: "Разрешены только публичные HTTP/HTTPS-адреса.",
      }),
    }));
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);
    await user.type(screen.getByLabelText("Публичный адрес сайта"), "http://127.0.0.1");
    await user.click(screen.getByRole("button", { name: "Анализировать сайт" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Разрешены только публичные HTTP/HTTPS-адреса.",
    );
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(FIVE_RECOMMENDATIONS[0])).not.toBeInTheDocument();
  });
});
