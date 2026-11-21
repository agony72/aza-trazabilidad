import { act, renderHook } from "@testing-library/react";

import { useValorDiferido } from "./useValorDiferido";

describe("useValorDiferido", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("entrega el valor solo cuando deja de cambiar", () => {
    const { result, rerender } = renderHook(({ valor }) => useValorDiferido(valor, 400), { initialProps: { valor: "" } });
    rerender({ valor: "L" });
    act(() => vi.advanceTimersByTime(200));
    rerender({ valor: "L-20" });
    act(() => vi.advanceTimersByTime(399));
    expect(result.current).toBe("");
    act(() => vi.advanceTimersByTime(1));
    expect(result.current).toBe("L-20");
  });
});
