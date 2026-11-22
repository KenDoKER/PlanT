import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { ApiError, api } from "../shared/api";
import { Brand, Button } from "../shared/UI";
import type { Workspace as Data } from "../shared/model";
import { Auth } from "./Auth";
import { Workspace } from "./Workspace";
import "./styles.css";

const client = new QueryClient({
  defaultOptions: { queries: { retry: false } },
});
function App() {
  const query = useQuery({
    queryKey: ["workspace"],
    queryFn: () => api<Data>("/workspace"),
    refetchInterval: (q) => (q.state.data ? 15000 : false),
  });
  if (query.error instanceof ApiError && query.error.status === 401)
    return <Auth />;
  if (query.data) return <Workspace w={query.data} />;
  return (
    <main className="loading">
      <Brand />
      {query.error ? (
        <>
          <p>Не удалось загрузить рабочее пространство.</p>
          <Button onClick={() => query.refetch()}>Повторить</Button>
        </>
      ) : (
        <p>Загружаем проекты…</p>
      )}
    </main>
  );
}
document.documentElement.dataset.theme =
  localStorage.getItem("plant-theme") || "light";
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>
  </BrowserRouter>,
);
