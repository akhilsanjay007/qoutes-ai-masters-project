import React from 'react';

interface ASCIITextProps {
  text: string;
  size?: number;
  waves?: boolean;
  className?: string;
}

const ASCIIText: React.FC<ASCIITextProps> = ({ 
  text, 
  size = 10, 
  waves = true,
  className = '' 
}) => {
  const chars = '@#$%&*+-=~<>[]{}()!?/\\|';
  
  const [displayText, setDisplayText] = React.useState('');
  const [iteration, setIteration] = React.useState(0);

  React.useEffect(() => {
    if (!waves) {
      setDisplayText(text);
      return;
    }

    // Start with random characters
    setDisplayText(text.split('').map(char => 
      char === ' ' ? ' ' : chars[Math.floor(Math.random() * chars.length)]
    ).join(''));

    let localIteration = 0;
    const totalDuration = 3000; // 3 seconds
    const intervalTime = 30;
    const totalIterations = totalDuration / intervalTime;
    const increment = text.length / totalIterations;
    
    const interval = setInterval(() => {
      setDisplayText(
        text
          .split('')
          .map((char, index) => {
            if (char === ' ') return ' ';
            
            if (index < localIteration) {
              return text[index];
            }
            
            return chars[Math.floor(Math.random() * chars.length)];
          })
          .join('')
      );

      if (localIteration >= text.length) {
        clearInterval(interval);
        setDisplayText(text);
      }

      localIteration += increment;
    }, intervalTime);

    return () => clearInterval(interval);
  }, [text, waves, chars]);

  return (
    <pre 
      className={`font-mono whitespace-pre ${className}`}
      style={{ fontSize: `${size}px`, lineHeight: 1.2 }}
    >
      {displayText}
    </pre>
  );
};

export default ASCIIText;
