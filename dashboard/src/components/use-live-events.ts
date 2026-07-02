"use client";

import * as React from "react";

import type { AppEvent } from "@/lib/types";

/**
 * Subscribe to the same-origin SSE proxy (`/api/events`) via EventSource and
 * invoke `onEvent` for every parsed event. Reconnection is handled by the
 * browser's EventSource automatically.
 */
export function useLiveEvents(onEvent: (event: AppEvent) => void) {
  const handlerRef = React.useRef(onEvent);
  handlerRef.current = onEvent;

  const [connected, setConnected] = React.useState(false);

  React.useEffect(() => {
    const source = new EventSource("/api/events");

    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);
    source.onmessage = (e) => {
      if (!e.data) return;
      try {
        handlerRef.current(JSON.parse(e.data) as AppEvent);
      } catch {
        /* ignore malformed frames */
      }
    };

    return () => source.close();
  }, []);

  return { connected };
}
