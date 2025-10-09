import PrismaticBurst from "@/components/PrismaticBurst";
import ASCIIText from "@/components/ui/ascii-text";
import TargetCursor from "@/components/TargetCursor";
import { useState, useEffect } from "react";
import { Link } from "react-router-dom";

const Index = () => {
  const [showLogo, setShowLogo] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      setShowLogo(true);
    }, 4000);

    return () => clearTimeout(timer);
  }, []);
  return (
    <div className="relative min-h-screen overflow-hidden">
      {/* Target Cursor */}
      <TargetCursor targetSelector=".cursor-target" spinDuration={2} />
      
      {/* PrismaticBurst Background - Auto-rotating */}
      <div className="fixed inset-0 z-0">
        <PrismaticBurst 
          animationType="rotate3d"
          intensity={3.9}
          speed={0.85}
          distort={2.6}
          rayCount={10}
        />
      </div>
      
      {/* 3D Model - Fully interactive */}
      <div className="fixed inset-0 z-10">
        <iframe 
          src='https://my.spline.design/nexbotrobotcharacterconcept-af4FxiYcgE8n8hhSiNt97Yy6/' 
          frameBorder='0' 
          width='100%' 
          height='100%'
          className="w-full h-full bg-transparent"
          title="3D Robot Model"
        />
      </div>

      {/* ASCII Logo - Top Left */}
      {showLogo && (
        <button 
          onClick={() => window.location.reload()}
          className="cursor-target fixed top-4 left-4 md:top-8 md:left-8 z-20 animate-fade-in cursor-pointer hover:opacity-80 transition-opacity duration-300 text-left"
          aria-label="Reload page"
        >
          <ASCIIText 
            text="Wisdom AI" 
            size={76} 
            waves={true}
            className="text-white drop-shadow-2xl font-bold"
          />
          <div className="mt-2 md:mt-4 animate-fade-in" style={{ animationDelay: '0.5s', animationFillMode: 'backwards' }}>
            <ASCIIText 
              text="Where Human Reflection Meets Machine Understanding." 
              size={12} 
              waves={true}
              className="text-white/90 drop-shadow-lg"
            />
          </div>
        </button>
      )}

      {/* Navigation Buttons - Right Side */}
      <div className="fixed right-4 md:right-8 bottom-8 md:bottom-auto md:top-1/2 md:-translate-y-1/2 z-20 flex flex-row md:flex-col gap-6">
        {[
          { label: "Reflect", path: "/reflect" },
          { label: "Random Quotes", path: "/random-quotes" },
          { label: "Browse", path: "/browse" },
          { label: "About", path: "/about" }
        ].map((button) => (
          <Link
            key={button.label}
            to={button.path}
            className="cursor-target group relative px-6 py-3 md:px-8 md:py-4 bg-white/10 backdrop-blur-md border border-white/20 rounded-lg hover:bg-white/20 hover:border-white/40 transition-all duration-300 active:scale-95 flex items-center justify-center flex-shrink-0 min-w-[182px] md:min-w-[208px]"
            aria-label={button.label}
          >
            <span className="text-white text-sm md:text-base font-medium whitespace-nowrap">
              {button.label}
            </span>
          </Link>
        ))}
      </div>
    </div>
  );
};

export default Index;
