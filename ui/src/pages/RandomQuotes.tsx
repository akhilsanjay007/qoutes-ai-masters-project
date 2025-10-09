import PrismaticBurst from "@/components/PrismaticBurst";
import Navbar from "@/components/Navbar";
import QuoteSlideshow from "@/components/QuoteSlideshow";

const RandomQuotes = () => {
  return (
    <div className="relative min-h-screen overflow-hidden">
      {/* PrismaticBurst Background */}
      <div className="fixed inset-0 z-0">
        <PrismaticBurst 
          animationType="hover"
          intensity={3.9}
          speed={0.85}
          distort={2.6}
          rayCount={10}
        />
      </div>

      <Navbar />

      <div className="relative z-10 pt-24 p-8 pb-16">
        <div className="max-w-4xl mx-auto space-y-8">
          <div className="text-center space-y-2">
            <h1 className="text-4xl font-bold text-white">Random Quotes</h1>
            <p className="text-white/80">Discover wisdom from various traditions</p>
          </div>
          
          <QuoteSlideshow />
        </div>
      </div>
    </div>
  );
};

export default RandomQuotes;
