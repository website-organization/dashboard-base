import type { CSSProperties, ReactNode } from "react";
import "./panorama-frame.css";

type PanoramaFrameProps = { children: ReactNode; label: string; ready: boolean; className?: string; style?: CSSProperties };

export function PanoramaFrame({ children, label, ready, className = "", style }: PanoramaFrameProps) {
  return (
    <div
      className={`website-panorama-frame ${className}`}
      aria-label={label}
      aria-busy={!ready}
      data-panorama-ready={ready}
      role="region"
      style={style}
    >
      <div className="website-panorama-content">{children}</div>
      {!ready && <div className="website-panorama-placeholder" aria-hidden="true" />}
    </div>
  );
}
