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

export interface CategoriesResponse {
  total: number;
  items: Array<{ name: string; count: number }>;
}

export interface AuthorsResponse {
  total: number;
  items: Array<{ name: string; count: number }>;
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

  getCategories: (params: {
    q?: string;
    tradition?: string;
    minCount?: number;
    limit?: number;
    offset?: number;
  } = {}) => {
    const sp = new URLSearchParams();
    if (params.q) sp.set("q", params.q);
    if (params.tradition) sp.set("tradition", params.tradition);
    if (params.minCount != null) sp.set("min_count", String(params.minCount));
    if (params.limit != null) sp.set("limit", String(params.limit));
    if (params.offset != null) sp.set("offset", String(params.offset));
    const qs = sp.toString();
    return jsonFetch<CategoriesResponse>(`/api/categories${qs ? `?${qs}` : ""}`);
  },

  getAuthors: (params: {
    q?: string;
    tradition?: string;
    category?: string;
    minCount?: number;
    limit?: number;
    offset?: number;
  } = {}) => {
    const sp = new URLSearchParams();
    if (params.q) sp.set("q", params.q);
    if (params.tradition) sp.set("tradition", params.tradition);
    if (params.category) sp.set("category", params.category);
    if (params.minCount != null) sp.set("min_count", String(params.minCount));
    if (params.limit != null) sp.set("limit", String(params.limit));
    if (params.offset != null) sp.set("offset", String(params.offset));
    const qs = sp.toString();
    return jsonFetch<AuthorsResponse>(`/api/authors${qs ? `?${qs}` : ""}`);
  },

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
    q?: string;
  }) => {
    const sp = new URLSearchParams({ page: String(params.page), page_size: String(params.pageSize) });
    if (params.tradition) sp.set("tradition", params.tradition);
    if (params.category) sp.set("category", params.category);
    if (params.author) sp.set("author", params.author);
    if (params.q) sp.set("q", params.q);
    return jsonFetch<ListQuotesResponse>(`/api/quotes?${sp.toString()}`);
  },
  
  getTtsAudio: async (
    text: string,
    options?: {
      voiceName?: string;
      audioFormat?: string;
      style?: string;
      styleDegree?: number;
      prosodyRate?: string;
      prosodyPitch?: string;
      prosodyVolume?: string;
    }
  ) => {
    const res = await fetch(`/api/tts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        voice_name: options?.voiceName,
        audio_format: options?.audioFormat,
        style: options?.style,
        style_degree: options?.styleDegree,
        prosody_rate: options?.prosodyRate,
        prosody_pitch: options?.prosodyPitch,
        prosody_volume: options?.prosodyVolume,
      }),
    });
    if (!res.ok) {
      const body = await res.text().catch(() => "");
      throw new Error(`TTS failed: ${res.status} ${res.statusText} ${body}`.trim());
    }
    const blob = await res.blob();
    return blob;
  },
};

export type { QuoteRecord as Quote };


