import PrismaticBurst from "@/components/PrismaticBurst";
import Navbar from "@/components/Navbar";
import QuoteBrowser from "@/components/QuoteBrowser";

const Browse = () => {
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

      <div className="relative z-10 pt-24 p-8">
        <div className="max-w-6xl mx-auto">
          <div className="mb-8">
            <h1 className="text-4xl font-bold text-white mb-2">Browse Quotes</h1>
            <p className="text-white/70">Explore our collection of 500,000 inspirational quotes</p>
          </div>
          <QuoteBrowser />
        </div>
      </div>
    </div>
  );
};

export default Browse;
