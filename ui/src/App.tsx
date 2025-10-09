import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { useEffect } from "react";
import { api } from "@/lib/api";
import Index from "./pages/Index";
import Reflect from "./pages/Reflect";
import RandomQuotes from "./pages/RandomQuotes";
import Browse from "./pages/Browse";
import About from "./pages/About";
import NotFound from "./pages/NotFound";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
      retry: 1,
    },
  },
});

const App = () => {
  useEffect(() => {
    // Prefetch random quotes (default filters)
    queryClient.prefetchQuery({
      queryKey: [
        "randomQuotes",
        { count: 10, tradition: undefined, category: undefined },
      ],
      queryFn: () => api.getRandomQuotes({ count: 10 }),
      staleTime: 60_000,
    });

    // Prefetch first page of browse list (default filters)
    queryClient.prefetchQuery({
      queryKey: [
        "listQuotes",
        {
          page: 1,
          pageSize: 50,
          tradition: undefined,
          category: undefined,
          author: undefined,
        },
      ],
      queryFn: () => api.listQuotes({ page: 1, pageSize: 50 }),
      staleTime: 60_000,
    });
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <Toaster />
        <Sonner />
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Index />} />
            <Route path="/reflect" element={<Reflect />} />
            <Route path="/random-quotes" element={<RandomQuotes />} />
            <Route path="/browse" element={<Browse />} />
            <Route path="/about" element={<About />} />
            {/* ADD ALL CUSTOM ROUTES ABOVE THE CATCH-ALL "*" ROUTE */}
            <Route path="*" element={<NotFound />} />
          </Routes>
        </BrowserRouter>
      </TooltipProvider>
    </QueryClientProvider>
  );
};

export default App;
