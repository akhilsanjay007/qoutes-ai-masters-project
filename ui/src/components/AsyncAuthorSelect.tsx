import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command";
import { Check, ChevronsUpDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { api } from "@/lib/api";

interface AsyncAuthorSelectProps {
  value: string;
  onChange: (value: string) => void;
  tradition?: string | undefined;
  category?: string | undefined;
  placeholder?: string;
  minCount?: number;
  limit?: number;
  className?: string;
}

function useDebounced<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(id);
  }, [value, delayMs]);
  return debounced;
}

export default function AsyncAuthorSelect({
  value,
  onChange,
  tradition,
  category,
  placeholder = "All authors",
  minCount = 2,
  limit = 50,
  className,
}: AsyncAuthorSelectProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const debounced = useDebounced(query, 250);

  const { data, isFetching } = useQuery({
    queryKey: [
      "authors",
      {
        q: debounced || undefined,
        tradition: tradition && tradition !== "all" ? tradition : undefined,
        category: category && category !== "all" ? category : undefined,
        minCount,
        limit,
      },
    ],
    queryFn: () =>
      api.getAuthors({
        q: debounced || undefined,
        tradition: tradition && tradition !== "all" ? tradition : undefined,
        category: category && category !== "all" ? category : undefined,
        minCount,
        limit,
      }),
    staleTime: 5 * 60 * 1000,
    keepPreviousData: true,
  });

  const items = useMemo(() => {
    const arr = data?.items ?? [];
    return [{ name: "all", count: 0 }, ...arr];
  }, [data]);

  const selectedLabel = useMemo(() => {
    if (!value || value === "all") return "All authors";
    return value
      .split(" ")
      .map((s) => (s ? s[0].toUpperCase() + s.slice(1) : s))
      .join(" ");
  }, [value]);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          role="combobox"
          aria-expanded={open}
          className={cn(
            "justify-between h-10",
            className || "w-full bg-background/50 border-white/20 text-foreground",
          )}
        >
          {selectedLabel || placeholder}
          <ChevronsUpDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-[var(--radix-popover-trigger-width)] p-0">
        <Command>
          <CommandInput
            placeholder="Search authors..."
            value={query}
            onValueChange={setQuery}
          />
          <CommandList>
            <CommandEmpty>No authors found.</CommandEmpty>
            <CommandGroup heading={isFetching ? "Loading..." : "Authors"}>
              {items.map((it) => (
                <CommandItem
                  key={it.name}
                  value={it.name}
                  onSelect={(val) => {
                    onChange(val);
                    setOpen(false);
                  }}
                >
                  <Check className={cn("mr-2 h-4 w-4", value === it.name ? "opacity-100" : "opacity-0")} />
                  {it.name === "all" ? "All authors" : it.name}
                  {it.name !== "all" ? (
                    <span className="ml-auto text-xs text-muted-foreground">{it.count.toLocaleString()}</span>
                  ) : null}
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}


