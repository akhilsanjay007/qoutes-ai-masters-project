import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Loader2, Volume2, RotateCcw, Send } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { api } from "@/lib/api";

const ReflectionPrompt = () => {
  const [prompt, setPrompt] = useState("");
  const [reflection, setReflection] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const { toast } = useToast();

  const handleSubmit = async () => {
    if (!prompt.trim()) {
      toast({
        title: "Empty prompt",
        description: "Please enter a prompt to reflect on.",
        variant: "destructive",
      });
      return;
    }

    setIsLoading(true);
    try {
      const res = await api.postRag(prompt);
      setReflection(res.answer || "");
      toast({ title: "Reflection generated", description: "Your reflection is ready." });
    } catch (error) {
      console.error("Error generating reflection:", error);
      toast({
        title: "Error",
        description: "Failed to generate reflection. Please try again.",
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleReset = () => {
    setPrompt("");
    setReflection("");
    if (isSpeaking) {
      setIsSpeaking(false);
    }
    if (audioUrl) {
      URL.revokeObjectURL(audioUrl);
      setAudioUrl(null);
    }
  };

  const handleTextToSpeech = async () => {
    if (!reflection) {
      toast({
        title: "No reflection",
        description: "Generate a reflection first to use text-to-speech.",
        variant: "destructive",
      });
      return;
    }

    try {
      if (isSpeaking) {
        setIsSpeaking(false);
        if (audioUrl) {
          URL.revokeObjectURL(audioUrl);
          setAudioUrl(null);
        }
        return;
      }

      const blob = await api.getTtsAudio(reflection);
      if (audioUrl) URL.revokeObjectURL(audioUrl);
      const url = URL.createObjectURL(blob);
      setAudioUrl(url);

      const audio = new Audio(url);
      audio.onended = () => {
        setIsSpeaking(false);
        URL.revokeObjectURL(url);
        setAudioUrl(null);
      };
      audio.onerror = () => {
        setIsSpeaking(false);
        URL.revokeObjectURL(url);
        setAudioUrl(null);
        toast({ title: "Speech error", description: "Failed to play audio.", variant: "destructive" });
      };
      setIsSpeaking(true);
      audio.play();
    } catch (err) {
      setIsSpeaking(false);
      toast({ title: "TTS error", description: (err as Error).message || "Failed to synthesize.", variant: "destructive" });
    }
  };

  return (
    <div className="w-full max-w-4xl mx-auto space-y-6">
      <Card className="bg-card/50 backdrop-blur-sm border-border/50">
        <CardHeader>
          <CardTitle className="text-2xl text-foreground">What's on your mind?</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <Textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Enter your thoughts, questions, or ideas here..."
            className="min-h-[120px] bg-background/80 resize-none text-foreground placeholder:text-muted-foreground"
            disabled={isLoading}
          />
          
          <div className="flex gap-2 flex-wrap">
            <Button
              onClick={handleSubmit}
              disabled={isLoading || !prompt.trim()}
              className="bg-primary text-primary-foreground hover:bg-primary/90"
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Getting Insight...
                </>
              ) : (
                <>
                  <Send className="w-4 h-4" />
                  Get Insight
                </>
              )}
            </Button>
            
            <Button
              onClick={handleReset}
              variant="outline"
              disabled={isLoading}
              className="border-border bg-background/80 text-foreground hover:bg-accent hover:text-accent-foreground"
            >
              <RotateCcw className="w-4 h-4" />
              Reset
            </Button>
          </div>
        </CardContent>
      </Card>

      {reflection && (
        <Card className="bg-card/50 backdrop-blur-sm border-border/50 animate-in fade-in slide-in-from-bottom-4 duration-500">
          <CardHeader className="flex flex-row items-center justify-end space-y-0 pb-4">
            <Button
              onClick={handleTextToSpeech}
              variant="ghost"
              size="sm"
              className="text-foreground hover:bg-accent hover:text-accent-foreground"
            >
              <Volume2 className={`w-5 h-5 ${isSpeaking ? 'animate-pulse' : ''}`} />
              {isSpeaking ? 'Stop' : 'Listen'}
            </Button>
          </CardHeader>
          <CardContent>
            <p className="text-foreground/90 whitespace-pre-wrap leading-relaxed">
              {reflection}
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export default ReflectionPrompt;
