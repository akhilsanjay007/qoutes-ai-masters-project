import PrismaticBurst from "@/components/PrismaticBurst";
import Navbar from "@/components/Navbar";
import LogoLoop from "@/components/LogoLoop";
import azureLogo from "@/assets/logos/azure.png";
import githubLogo from "@/assets/logos/github.svg";
import reactLogo from "@/assets/logos/react.svg";
import dockerLogo from "@/assets/logos/docker.svg";
import pytestLogo from "@/assets/logos/pytest.svg";
import fastapiLogo from "@/assets/logos/fastapi.svg";
import pythonLogo from "@/assets/logos/python.svg";
import huggingfaceLogo from "@/assets/logos/huggingface.svg";
import openaiLogo from "@/assets/logos/openai.svg";

const About = () => {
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
        <div className="max-w-4xl mx-auto">
          <h1 className="text-4xl md:text-5xl font-bold text-white mb-8">About Wisdom Synthesis AI</h1>
          
          <div className="space-y-6 text-white/90 text-lg leading-relaxed">
            <p>
              Wisdom Synthesis AI is an academic project developed by <strong className="text-white">Akhil Sanjay Kumar Duddy</strong> as part of the Master of Science in Information Technology program at the University of New Hampshire.
              This project explores the intersection of artificial intelligence, philosophy, and human reflection, aiming to create a system that can retrieve and synthesize wisdom drawn from centuries of human thought.
            </p>

            <p>
              At its core, the application is powered by a curated dataset of over <strong className="text-white">500,000 quotes</strong> sourced from Manan Nayak's "Quotes 500k" dataset on Kaggle.
              These quotes encompass a broad spectrum of perspectives — from philosophers, writers, spiritual leaders, scientists, and modern thinkers — representing diverse traditions, eras, and worldviews.
            </p>

            <p>
              The system combines semantic retrieval and large-language-model generation to provide reflective, context-aware responses to user prompts.
              It integrates:
            </p>

            <ul className="list-disc list-inside space-y-2 ml-4">
              <li>Vector search through <strong className="text-white">ChromaDB</strong> for semantic matching</li>
              <li><strong className="text-white">OpenAI GPT-4o-mini</strong> (via Azure OpenAI Service) for synthesis and reflection</li>
              <li>A <strong className="text-white">React + CSS and Spline</strong> frontend for interactive user experience</li>
              <li><strong className="text-white">FastAPI backend</strong> with modular orchestration connecting retrieval and generation pipelines</li>
            </ul>

            <p>
              The goal of Wisdom Synthesis AI is not only to answer questions but to encourage introspection, helping users engage with timeless human insights in a meaningful way.
            </p>

            <div className="mt-12 pt-8 border-t border-white/20">
              <h2 className="text-3xl font-bold text-white mb-6">Developer</h2>
              
              <div className="space-y-4">
                <p className="text-xl font-semibold text-white">Akhil Sanjay Kumar Duddy</p>
                <p className="text-white/80">Graduate Student – M.S. Information Technology</p>
                <p className="text-white/80">University of New Hampshire</p>
                
                <div className="flex flex-col sm:flex-row gap-4 mt-6">
                  <a 
                    href="https://www.linkedin.com/in/akhilsanjay/" 
                    target="_blank" 
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-2 px-4 py-2 bg-white/10 hover:bg-white/20 border border-white/20 rounded-lg transition-all text-white"
                  >
                    🌐 LinkedIn
                  </a>
                  <a 
                    href="https://github.com/akhilsanjay007" 
                    target="_blank" 
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-2 px-4 py-2 bg-white/10 hover:bg-white/20 border border-white/20 rounded-lg transition-all text-white"
                  >
                    💻 GitHub
                  </a>
                  <a 
                    href="mailto:akhilsanjaykumarduddy@gmail.com"
                    className="inline-flex items-center gap-2 px-4 py-2 bg-white/10 hover:bg-white/20 border border-white/20 rounded-lg transition-all text-white"
                  >
                    📧 Email
                  </a>
                </div>
              </div>
            </div>

            <div className="mt-12 pt-8 border-t border-white/20">
              <h2 className="text-3xl font-bold text-white mb-8">Technologies Used</h2>
              
              <div className="grid md:grid-cols-2 gap-6 mb-10">
                <div className="space-y-3">
                  <h3 className="text-xl font-semibold text-white mb-2">AI / ML Stack</h3>
                  <ul className="list-disc list-inside space-y-1 text-white/80">
                    <li>OpenAI GPT-4o-mini</li>
                    <li>LlamaIndex</li>
                    <li>ChromaDB</li>
                    <li>Hugging Face Embeddings</li>
                  </ul>
                </div>

                <div className="space-y-3">
                  <h3 className="text-xl font-semibold text-white mb-2">Backend</h3>
                  <ul className="list-disc list-inside space-y-1 text-white/80">
                    <li>Python</li>
                    <li>FastAPI</li>
                    <li>Docker</li>
                    <li>Pytest</li>
                  </ul>
                </div>

                <div className="space-y-3">
                  <h3 className="text-xl font-semibold text-white mb-2">Frontend</h3>
                  <ul className="list-disc list-inside space-y-1 text-white/80">
                    <li>React</li>
                    <li>CSS</li>
                    <li>Framer Motion</li>
                    <li>Spline 3D</li>
                  </ul>
                </div>

                <div className="space-y-3">
                  <h3 className="text-xl font-semibold text-white mb-2">Deployment</h3>
                  <ul className="list-disc list-inside space-y-1 text-white/80">
                    <li>Microsoft Azure</li>
                    <li>GitHub Actions</li>
                  </ul>
                </div>
              </div>

              <div className="mb-8">
                <h3 className="text-xl font-semibold text-white mb-2">Dataset</h3>
                <p className="text-white/80">
                  <a 
                    href="https://www.kaggle.com/datasets/manann/quotes-500k" 
                    target="_blank" 
                    rel="noopener noreferrer"
                    className="hover:text-white transition-colors underline"
                  >
                    Quotes 500k by Manan Nayak
                  </a>
                </p>
              </div>

              <LogoLoop
                logos={[
                  { src: pythonLogo, alt: "Python", title: "Python" },
                  { src: fastapiLogo, alt: "FastAPI", title: "FastAPI" },
                  { src: openaiLogo, alt: "OpenAI", title: "OpenAI" },
                  { src: azureLogo, alt: "Azure", title: "Azure" },
                  { src: reactLogo, alt: "React", title: "React" },
                  { src: dockerLogo, alt: "Docker", title: "Docker" },
                  { src: pytestLogo, alt: "Pytest", title: "Pytest" },
                  { src: githubLogo, alt: "GitHub", title: "GitHub" },
                  { src: huggingfaceLogo, alt: "Hugging Face", title: "Hugging Face" }
                ]}
                speed={50}
                logoHeight={40}
                gap={48}
                fadeOut={true}
                scaleOnHover={true}
                pauseOnHover={true}
                ariaLabel="Technologies used in this project"
                className="white-logos"
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default About;
