export interface RagResponse {
  answer: string;
  context: Array<Record<string, unknown>>;
}

export interface QuoteRecord {
  id?: string;
  text: string;
  author?: string;
  source?: string;
  categories?: string[] | string;
  tradition?: string;
  [key: string]: unknown;
}

export interface RandomQuotesResponse {
  count: number;
  items: QuoteRecord[];
}

export interface ListQuotesResponse {
  page: number;
  page_size: number;
  total: number;
  has_next: boolean;
  items: QuoteRecord[];
}

export interface TraditionsResponse {
  items: string[];
}

async function jsonFetch<T>(input: RequestInfo, init?: RequestInit): Promise<T> {
  const res = await fetch(input, init);
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`Request failed: ${res.status} ${res.statusText} ${body}`.trim());
  }
  return res.json() as Promise<T>;
}

export const api = {
  postRag: (query: string, topK?: number) =>
    jsonFetch<RagResponse>("/api/rag", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, top_k: topK }),
    }),

  getTraditions: () => jsonFetch<TraditionsResponse>("/api/traditions"),

  getRandomQuotes: (params: { count?: number; tradition?: string; category?: string } = {}) => {
    const sp = new URLSearchParams();
    if (params.count && params.count > 0) sp.set("count", String(params.count));
    if (params.tradition) sp.set("tradition", params.tradition);
    if (params.category) sp.set("category", params.category);
    const qs = sp.toString();
    return jsonFetch<RandomQuotesResponse>(`/api/quotes/random${qs ? `?${qs}` : ""}`);
  },

  listQuotes: (params: {
    page: number;
    pageSize: number;
    tradition?: string;
    category?: string;
    author?: string;
  }) => {
    const sp = new URLSearchParams({ page: String(params.page), page_size: String(params.pageSize) });
    if (params.tradition) sp.set("tradition", params.tradition);
    if (params.category) sp.set("category", params.category);
    if (params.author) sp.set("author", params.author);
    return jsonFetch<ListQuotesResponse>(`/api/quotes?${sp.toString()}`);
  },
};

export type { QuoteRecord as Quote };


