import { useState, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ChevronLeft, ChevronRight, Dice6, Play, Pause } from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useToast } from "@/hooks/use-toast";
import { api, type Quote } from "@/lib/api";


const QuoteSlideshow = () => {
  const [quotes, setQuotes] = useState<Quote[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [tradition, setTradition] = useState<string>("all");
  const [category, setCategory] = useState<string>("all");
  const { toast } = useToast();

  // Dynamic traditions loaded from backend plus an "all" option
  const [traditions, setTraditions] = useState<string[]>(["all"]);
  const categories = ["all", "Wisdom", "Compassion", "Truth", "Peace", "Love", "Mindfulness"];

  useEffect(() => {
    api
      .getTraditions()
      .then((res) => {
        const items = Array.isArray(res.items) ? res.items.filter(Boolean) : [];
        setTraditions(["all", ...items]);
      })
      .catch(() => {
        // If fetching traditions fails, keep default ["all"] to avoid breaking UI
      });
  }, []);

  const { refetch, isFetching, data, error } = useQuery({
    queryKey: [
      "randomQuotes",
      {
        count: 10,
        tradition: tradition === "all" ? undefined : tradition,
        category: category === "all" ? undefined : category,
      },
    ],
    queryFn: () =>
      api.getRandomQuotes({
        count: 10,
        tradition: tradition === "all" ? undefined : tradition,
        category: category === "all" ? undefined : category,
      }),
    staleTime: 60_000,
    select: (res) =>
      (res.items || []).map((it) => ({
        text: String(it.text ?? ""),
        author: String(it.author ?? "Unknown"),
        tradition: typeof it.tradition === "string" ? it.tradition : undefined,
        category: Array.isArray(it.categories)
          ? (it.categories[0] as string | undefined)
          : typeof it.categories === "string"
          ? it.categories
          : undefined,
      })),
  });

  useEffect(() => {
    // Keep local state for slideshow controls and transitions
    // Update when query data changes via select mapping on refetch or key change
    setIsLoading(isFetching);
  }, [isFetching]);

  useEffect(() => {
    if (data) {
      setQuotes(data as unknown as Quote[]);
      setCurrentIndex(0);
    }
  }, [data]);

  useEffect(() => {
    if (error) {
      toast({
        title: "Error",
        description: "Failed to fetch quotes. Please try again.",
        variant: "destructive",
      });
    }
  }, [error, toast]);

  useEffect(() => {
    if (!isPlaying || quotes.length === 0) return;

    const interval = setInterval(() => {
      setCurrentIndex((prev) => (prev + 1) % quotes.length);
    }, 5000);

    return () => clearInterval(interval);
  }, [isPlaying, quotes.length]);

  const handlePrevious = () => {
    setCurrentIndex((prev) => (prev - 1 + quotes.length) % quotes.length);
  };

  const handleNext = () => {
    setCurrentIndex((prev) => (prev + 1) % quotes.length);
  };

  const handleRandomize = () => {
    refetch().then((res) => {
      if (res.data) {
        setQuotes(res.data as unknown as Quote[]);
        setCurrentIndex(0);
      }
    });
  };

  const handleFilterChange = () => {
    // Key change triggers refetch via useEffect above
  };

  if (quotes.length === 0 && !isLoading) {
    return (
      <div className="w-full max-w-4xl mx-auto text-center">
        <Card className="bg-card/50 backdrop-blur-sm border-border/50">
          <CardContent className="p-12">
            <p className="text-foreground/70">No quotes available. Click randomize to load quotes.</p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="w-full max-w-4xl mx-auto space-y-6">
      {/* Filters and Controls */}
      <div className="flex flex-wrap gap-4 items-center justify-between">
        <div className="flex flex-wrap gap-3 items-center">
          <Select value={tradition} onValueChange={(value) => { setTradition(value); handleFilterChange(); }}>
            <SelectTrigger className="w-[180px] bg-background/80 border-border text-foreground">
              <SelectValue placeholder="Select tradition" />
            </SelectTrigger>
            <SelectContent className="bg-background border-border z-50">
              {traditions.map((t) => (
                <SelectItem key={t} value={t} className="text-foreground">
                  {t === "all" ? "All Traditions" : t}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <Select value={category} onValueChange={(value) => { setCategory(value); handleFilterChange(); }}>
            <SelectTrigger className="w-[180px] bg-background/80 border-border text-foreground">
              <SelectValue placeholder="Select category" />
            </SelectTrigger>
            <SelectContent className="bg-background border-border z-50">
              {categories.map((c) => (
                <SelectItem key={c} value={c} className="text-foreground">
                  {c === "all" ? "All Categories" : c}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="flex gap-2">
          <Button
            onClick={handleRandomize}
            disabled={isLoading}
            variant="outline"
            className="border-border bg-background/80 text-foreground hover:bg-accent hover:text-accent-foreground"
          >
            <Dice6 className="w-4 h-4" />
            Randomize
          </Button>
          
          <Button
            onClick={() => setIsPlaying(!isPlaying)}
            variant="outline"
            size="icon"
            className="border-border bg-background/80 text-foreground hover:bg-accent hover:text-accent-foreground"
          >
            {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
          </Button>
        </div>
      </div>

      {/* Quote Display */}
      <Card className="bg-card/50 backdrop-blur-sm border-border/50">
        <CardContent className="p-8 md:p-12">
          {isLoading ? (
            <div className="text-center py-16">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mx-auto"></div>
              <p className="text-foreground/70 mt-4">Loading quotes...</p>
            </div>
          ) : quotes.length > 0 ? (
            <div className="space-y-8 animate-in fade-in duration-500" key={currentIndex}>
              <blockquote className="text-xl md:text-2xl text-foreground/90 leading-relaxed text-center italic">
                "{quotes[currentIndex].text}"
              </blockquote>
              
              <div className="text-center space-y-2">
                <p className="text-lg text-foreground font-semibold">
                  — {quotes[currentIndex].author}
                </p>
              </div>

              {/* Navigation */}
              <div className="flex items-center justify-center gap-4 pt-4">
                <Button
                  onClick={handlePrevious}
                  variant="ghost"
                  size="icon"
                  className="text-foreground hover:bg-accent hover:text-accent-foreground"
                >
                  <ChevronLeft className="w-5 h-5" />
                </Button>
                
                <div className="flex gap-1.5">
                  {quotes.map((_, index) => (
                    <button
                      key={index}
                      onClick={() => setCurrentIndex(index)}
                      className={`w-2 h-2 rounded-full transition-all ${
                        index === currentIndex
                          ? "bg-primary w-6"
                          : "bg-muted-foreground/30 hover:bg-muted-foreground/50"
                      }`}
                    />
                  ))}
                </div>
                
                <Button
                  onClick={handleNext}
                  variant="ghost"
                  size="icon"
                  className="text-foreground hover:bg-accent hover:text-accent-foreground"
                >
                  <ChevronRight className="w-5 h-5" />
                </Button>
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
};

export default QuoteSlideshow;
