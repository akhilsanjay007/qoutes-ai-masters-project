import { Link, useLocation } from "react-router-dom";
import { Home, Sparkles, Quote, Library, Info } from "lucide-react";

const Navbar = () => {
  const location = useLocation();
  
  const navItems = [
    { label: "Home", path: "/", icon: Home },
    { label: "Reflect", path: "/reflect", icon: Sparkles },
    { label: "Random Quotes", path: "/random-quotes", icon: Quote },
    { label: "Browse", path: "/browse", icon: Library },
    { label: "About", path: "/about", icon: Info }
  ];

  const isActive = (path: string) => location.pathname === path;

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 px-4 py-4 md:px-8">
      <div className="max-w-7xl mx-auto">
        <div className="flex items-center justify-around gap-2 md:gap-4 px-6 py-3 bg-white/10 backdrop-blur-md border border-white/20 rounded-lg">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.path);
            
            return (
              <Link
                key={item.path}
                to={item.path}
                className={`flex items-center gap-2 px-3 md:px-4 py-2 rounded-md transition-all duration-300 whitespace-nowrap flex-1 justify-center ${
                  active 
                    ? 'bg-white/20 text-white border border-white/30' 
                    : 'text-white/70 hover:text-white hover:bg-white/10'
                }`}
              >
                <Icon className="w-4 h-4 flex-shrink-0" />
                <span className="hidden sm:inline text-sm">{item.label}</span>
              </Link>
            );
          })}
        </div>
      </div>
    </nav>
  );
};

export default Navbar;
