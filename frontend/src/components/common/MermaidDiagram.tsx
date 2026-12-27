import mermaid from 'mermaid';
import { useEffect, useId, useState } from 'react';

let mermaidInitialized = false;

function ensureMermaidInit() {
  if (mermaidInitialized) return;
  mermaid.initialize({
    startOnLoad: false,
    securityLevel: 'strict',
    theme: 'base',
    themeVariables: {
      primaryColor: '#EFF7F8',
      primaryBorderColor: '#0F5C66',
      primaryTextColor: '#1F2428',
      secondaryColor: '#FEF8EC',
      tertiaryColor: '#FDF2F2',
      lineColor: '#525960',
      fontFamily: '"IBM Plex Sans", "Inter", sans-serif',
      fontSize: '12px',
    },
    flowchart: {
      curve: 'basis',
      padding: 12,
    },
  });
  mermaidInitialized = true;
}

interface MermaidDiagramProps {
  chart: string;
}

export function MermaidDiagram({ chart }: MermaidDiagramProps) {
  const reactId = useId().replace(/[^a-zA-Z0-9_-]/g, '');
  const [svg, setSvg] = useState<string>('');
  const [renderError, setRenderError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    ensureMermaidInit();
    const renderId = `trace-mermaid-${reactId}-${Date.now()}`;
    mermaid
      .render(renderId, chart)
      .then((res) => {
        if (!cancelled) {
          setSvg(res.svg);
          setRenderError(null);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setRenderError(err instanceof Error ? err.message : 'Unable to render diagram');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [chart, reactId]);

  if (renderError) {
    return (
      <div className="rounded border border-[#E7CFA6] bg-[#FEF8EC] p-2.5 text-xs text-[#6B4005]">
        Flow preview unavailable: {renderError}
      </div>
    );
  }

  if (!svg) {
    return (
      <div className="rounded border border-[#E2DFD7] bg-[#FAF9F6] p-4 text-center text-xs text-[#525960]">
        Rendering flow diagram...
      </div>
    );
  }

  return (
    <div
      className="overflow-x-auto rounded-md border border-[#E2DFD7] bg-white p-3 [&_svg]:mx-auto [&_svg]:h-auto [&_svg]:max-w-full"
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}
