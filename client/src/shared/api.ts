import { useMutation, useQueryClient } from "@tanstack/react-query";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  method = "GET",
  data?: unknown,
): Promise<T> {
  const res = await fetch("/api" + path, {
    method,
    headers: method === "GET" ? {} : { "Content-Type": "application/json" },
    body: method === "GET" ? undefined : JSON.stringify(data ?? {}),
  });
  if (!res.ok) {
    const reply = await res.json().catch(() => ({}));
    throw new ApiError(
      reply.error ||
        (res.status === 429
          ? "Слишком много запросов. Попробуйте через минуту."
          : "Не удалось выполнить запрос"),
      res.status,
    );
  }
  return res.json();
}
export function useWrite(
  onSuccess?: (result: { id?: number; url?: string }) => void,
) {
  const cache = useQueryClient();
  return useMutation({
    mutationFn: ({
      path,
      method,
      data,
    }: {
      path: string;
      method?: string;
      data?: unknown;
    }) => api<{ id?: number; url?: string }>(path, method || "POST", data),
    onSuccess: async (result) => {
      await cache.invalidateQueries({ queryKey: ["workspace"] });
      await cache.invalidateQueries({ queryKey: ["activity"] });
      await cache.invalidateQueries({ queryKey: ["analytics"] });
      onSuccess?.(result);
    },
    onError: (e) => {
      if (e instanceof ApiError && (e.status === 401 || e.status === 409))
        void cache.invalidateQueries({ queryKey: ["workspace"] });
    },
  });
}
