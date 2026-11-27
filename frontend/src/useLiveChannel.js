import { useEffect, useRef, useState } from "react";

/**
 * Subscribes to a backend WebSocket channel with automatic reconnection.
 * While disconnected it falls back to polling `poll` so the screen never goes stale
 * on intermittent mobile connections.
 */
export function useLiveChannel(path, { onMessage, poll, pollMs = 10000 }) {
  const [connected, setConnected] = useState(false);
  const handlers = useRef({ onMessage, poll });
  handlers.current = { onMessage, poll };

  useEffect(() => {
    if (!path) return;
    let ws;
    let retryTimer;
    let pollTimer;
    let attempts = 0;
    let stopped = false;

    const startPolling = () => {
      if (pollTimer || !handlers.current.poll) return;
      pollTimer = setInterval(() => handlers.current.poll?.(), pollMs);
    };
    const stopPolling = () => {
      clearInterval(pollTimer);
      pollTimer = null;
    };

    const connect = () => {
      clearTimeout(retryTimer);
      const proto = location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${location.host}${path}`);

      ws.onopen = () => {
        attempts = 0;
        setConnected(true);
        stopPolling();
      };
      ws.onmessage = (e) => handlers.current.onMessage?.(JSON.parse(e.data));
      ws.onclose = () => {
        setConnected(false);
        if (stopped) return;
        startPolling();
        // Exponential backoff capped at 15s.
        retryTimer = setTimeout(connect, Math.min(1000 * 2 ** attempts++, 15000));
      };
      ws.onerror = () => ws.close();
    };

    // Reconnect immediately when the phone regains network or the tab becomes visible.
    const reconnectNow = () => {
      if (ws?.readyState === WebSocket.CLOSED) {
        attempts = 0;
        connect();
      }
    };
    const onVisible = () => document.visibilityState === "visible" && reconnectNow();

    connect();
    window.addEventListener("online", reconnectNow);
    document.addEventListener("visibilitychange", onVisible);
    const keepAlive = setInterval(() => ws?.readyState === WebSocket.OPEN && ws.send("ping"), 25000);

    return () => {
      stopped = true;
      clearTimeout(retryTimer);
      clearInterval(keepAlive);
      stopPolling();
      window.removeEventListener("online", reconnectNow);
      document.removeEventListener("visibilitychange", onVisible);
      ws?.close();
    };
  }, [path, pollMs]);

  return connected;
}
