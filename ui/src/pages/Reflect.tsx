import PrismaticBurst from "@/components/PrismaticBurst";
import Navbar from "@/components/Navbar";
import ReflectionPrompt from "@/components/ReflectionPrompt";

const Reflect = () => {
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
            <p className="text-white text-lg">Take a moment to contemplate and gain insights</p>
          </div>
          
          <ReflectionPrompt />
        </div>
      </div>
    </div>
  );
};

export default Reflect;
