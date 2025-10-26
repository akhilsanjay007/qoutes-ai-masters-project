import { useState, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Pagination,
  PaginationContent,
  PaginationItem,
  PaginationLink,
  PaginationNext,
  PaginationPrevious,
} from "@/components/ui/pagination";
import { Search, Loader2, Volume2 } from "lucide-react";
import { api, type Quote as ApiQuote } from "@/lib/api";
import AsyncCategorySelect from "@/components/AsyncCategorySelect";
import AsyncAuthorSelect from "@/components/AsyncAuthorSelect";

interface Quote {
  quote: string;
  author: string;
  tradition?: string;
  category?: string;
}

const QuoteBrowser = () => {
  const [quotes, setQuotes] = useState<Quote[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchKeyword, setSearchKeyword] = useState("");
  const [tradition, setTradition] = useState<string>("");
  const [category, setCategory] = useState<string>("");
  const [traditions, setTraditions] = useState<string[]>(["all"]);
  const [author, setAuthor] = useState<string>("");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const pageSize = 50;

  const { data, isFetching, error } = useQuery({
    queryKey: [
      "listQuotes",
      {
        page,
        pageSize,
        tradition: tradition && tradition !== "all" ? tradition : undefined,
        category: category && category !== "all" ? category : undefined,
        author: author || undefined,
        q: searchKeyword || undefined,
      },
    ],
    queryFn: () =>
      api.listQuotes({
        page,
        pageSize,
        tradition: tradition && tradition !== "all" ? tradition : undefined,
        category: category && category !== "all" ? category : undefined,
        author: author || undefined,
        q: searchKeyword || undefined,
      }),
    select: (res) => ({
      total: res.total,
      items: (res.items || []).map((it: ApiQuote) => ({
        quote: String((it as any).text ?? ""),
        author: String(it.author ?? "Unknown"),
        tradition: typeof it.tradition === "string" ? it.tradition : undefined,
        category: Array.isArray(it.categories)
          ? ((it.categories[0] as string) || undefined)
          : typeof it.categories === "string"
          ? it.categories
          : undefined,
      })),
    }),
    staleTime: 60_000,
    placeholderData: (prev) => prev, // keep previous page data while fetching next
  });

  useEffect(() => {
    setLoading(isFetching);
  }, [isFetching]);

  useEffect(() => {
    api
      .getTraditions()
      .then((res) => {
        const items = Array.isArray(res.items) ? res.items.filter(Boolean) : [];
        setTraditions(["all", ...items]);
      })
      .catch(() => {
        // ignore; keep default
      });
  }, []);

  useEffect(() => {
    if (data) {
      setQuotes(data.items as Quote[]);
      setTotalPages(Math.max(1, Math.ceil(data.total / pageSize)));
    }
  }, [data]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    // Triggered by key changes in useQuery via dependencies
  };

  const handleReset = () => {
    setSearchKeyword("");
    setTradition("");
    setCategory("");
    setAuthor("");
    setPage(1);
  };

  const handleTextToSpeech = async (quote: Quote) => {
    try {
      const text = `${quote.quote} — ${quote.author}`;
      const blob = await api.getTtsAudio(text);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.onended = () => URL.revokeObjectURL(url);
      audio.onerror = () => URL.revokeObjectURL(url);
      audio.play();
    } catch (err) {
      console.error("TTS failed", err);
    }
  };

  return (
    <div className="space-y-6">
      {/* Search and Filters */}
      <Card className="sticky top-20 z-20 bg-background/80 backdrop-blur-md border-white/10">
        <CardContent className="pt-6 space-y-4">
          <form onSubmit={handleSearch} className="flex gap-2">
            <div className="flex-1">
              <Input
                placeholder="Search quotes by keywords..."
                value={searchKeyword}
                onChange={(e) => setSearchKeyword(e.target.value)}
                className="bg-background/50 border-white/20 text-foreground placeholder:text-muted-foreground"
              />
            </div>
            <Button type="submit" size="icon" variant="default">
              <Search className="h-4 w-4" />
            </Button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="space-y-2">
              <Label className="text-foreground">Tradition</Label>
              <Select value={tradition} onValueChange={setTradition}>
                <SelectTrigger className="bg-background/50 border-white/20 text-foreground">
                  <SelectValue placeholder="All traditions" />
                </SelectTrigger>
                <SelectContent className="bg-background border-white/20">
                  {traditions.map((t) => (
                    <SelectItem key={t} value={t}>
                      {t === "all" ? "All traditions" : t}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <Label className="text-foreground">Category</Label>
              <AsyncCategorySelect
                value={category || "all"}
                onChange={(val) => { setCategory(val); setPage(1); }}
                tradition={tradition}
                minCount={5}
                limit={50}
                className="w-full bg-background/50 border-white/20 text-foreground"
              />
            </div>

            <div className="space-y-2">
              <Label className="text-foreground">Author</Label>
              <AsyncAuthorSelect
                value={author || "all"}
                onChange={(val) => { setAuthor(val === "all" ? "" : val); setPage(1); }}
                tradition={tradition}
                category={category}
                minCount={2}
                limit={50}
                className="w-full bg-background/50 border-white/20 text-foreground"
              />
            </div>
          </div>

          <div className="flex justify-end">
            <Button
              type="button"
              variant="outline"
              onClick={handleReset}
              className="bg-background/50 border-white/20 text-foreground hover:bg-white/10"
            >
              Reset Filters
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Results */}
      {loading ? (
        <div className="flex justify-center items-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-foreground" />
        </div>
      ) : (
        <>
          <div className="grid gap-4">
            {quotes.map((quote, index) => (
              <Card
                key={index}
                className="bg-background/50 backdrop-blur-sm border-white/10"
              >
                <CardContent className="pt-6">
                  <p className="text-foreground text-lg mb-4 leading-relaxed">
                    "{quote.quote}"
                  </p>
                  <div className="flex items-center justify-between">
                    <p className="text-foreground/80 font-semibold">
                      — {quote.author}
                    </p>
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={() => handleTextToSpeech(quote)}
                      className="text-foreground/70 hover:text-foreground hover:bg-white/10"
                      title="Listen to quote"
                    >
                      <Volume2 className="h-5 w-5" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Pagination */}
          <Pagination>
            <PaginationContent>
              <PaginationItem>
                <PaginationPrevious
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className={page === 1 ? "pointer-events-none opacity-50" : "cursor-pointer"}
                />
              </PaginationItem>
              
              {[...Array(Math.min(5, totalPages))].map((_, i) => {
                const pageNum = Math.max(1, page - 2) + i;
                if (pageNum > totalPages) return null;
                return (
                  <PaginationItem key={pageNum}>
                    <PaginationLink
                      onClick={() => setPage(pageNum)}
                      isActive={page === pageNum}
                      className="cursor-pointer"
                    >
                      {pageNum}
                    </PaginationLink>
                  </PaginationItem>
                );
              })}

              <PaginationItem>
                <PaginationNext
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className={page === totalPages ? "pointer-events-none opacity-50" : "cursor-pointer"}
                />
              </PaginationItem>
            </PaginationContent>
          </Pagination>

          <p className="text-center text-muted-foreground text-sm">
            Page {page} of {totalPages.toLocaleString()} • Showing {quotes.length} of 500,000 quotes
          </p>
        </>
      )}
    </div>
  );
};

export default QuoteBrowser;
