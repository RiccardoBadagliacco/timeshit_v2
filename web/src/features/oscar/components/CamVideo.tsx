"use client";

import { useEffect, useRef } from "react";

interface CamVideoProps {
  stream: MediaStream;
  className?: string;
}

// Muted on purpose: the room only ever sees video, and a muted video may autoplay without a gesture.
export function CamVideo({ stream, className }: CamVideoProps) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const video = ref.current;
    if (!video) return;
    video.srcObject = stream;
    video.play().catch(() => undefined);
    return () => {
      video.srcObject = null;
    };
  }, [stream]);
  return <video ref={ref} autoPlay playsInline muted className={className} />;
}
